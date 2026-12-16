"""Создаёт в Superset дашборд user23_taxi по данным ДЗ 6 (Cloudberry) и проверяет его.

python dashboard.py          подключение, датасеты, графики, дашборд
python dashboard.py --check  сверка данных каждого графика с прямым SQL в Cloudberry
"""
import json
import os
import sys
from datetime import date, datetime, time, timezone
from decimal import Decimal
from pathlib import Path

import psycopg2
import requests

URL = os.environ["SUPERSET_URL"]
USER = os.environ["SUPERSET_USER"]
PASSWORD = os.environ["SUPERSET_PASSWORD"]

PG = dict(host="team-05-nn", port=5432, dbname="idp", user="team23")
DATABASE_NAME = "team23_cloudberry"
SCHEMA = "team23"
DASHBOARD_TITLE = f"{USER}_taxi"
DASHBOARD_SLUG = f"{USER}-taxi"
HOURS_RANGE = ("2024-01-01", "2024-01-03")

# у зоны 265 нет района, у зоны 264 нет названия
ZONES_SQL = """SELECT t.pickup_at, t.vendor_id, t.trip_distance, t.amount_cents,
       COALESCE(z.borough, 'Outside of NYC') AS borough,
       COALESCE(z.zone, 'Unknown') AS zone
FROM team23.team23_taxi t
JOIN public.taxi_zones z ON z.location_id = t.pickup_zone_id"""


def metric(name, label, sql):
    return {"expressionType": "SQL", "sqlExpression": sql, "label": label,
            "hasCustomLabel": True, "optionName": f"metric_{name}"}


TRIPS = metric("trips", "Поездки", "COUNT(*)")
REVENUE = metric("revenue", "Выручка", "ROUND(SUM(amount_cents) / 100.0, 2)")
AVG_DIST = metric("avg_distance", "Средняя дистанция", "ROUND(AVG(trip_distance), 2)")
HOURS_FILTER = {"expressionType": "SIMPLE", "clause": "WHERE", "subject": "pickup_at",
                "operator": "TEMPORAL_RANGE", "comparator": " : ".join(HOURS_RANGE)}

# (название, датасет, viz_type, params, ширина, высота, SQL для сверки)
CHARTS = [
    ("Всего поездок", "team23_taxi", "big_number_total",
     {"metric": TRIPS, "y_axis_format": ",d"},
     3, 40, "SELECT COUNT(*) FROM team23.team23_taxi"),
    ("Выручка, $", "team23_taxi", "big_number_total",
     {"metric": REVENUE, "y_axis_format": ",.2f"},
     3, 40, "SELECT ROUND(SUM(amount_cents) / 100.0, 2) FROM team23.team23_taxi"),
    ("Поездки по перевозчикам", "team23_taxi", "pie",
     {"metric": TRIPS, "groupby": ["vendor_id"], "row_limit": 10, "donut": True,
      "show_labels": True, "label_type": "key_percent", "show_legend": True},
     6, 40, "SELECT vendor_id, COUNT(*) FROM team23.team23_taxi GROUP BY 1 ORDER BY 2 DESC"),
    ("Поездки по часам, 1–2 января 2024", "team23_taxi", "echarts_timeseries_line",
     {"x_axis": "pickup_at", "time_grain_sqla": "PT1H", "metrics": [TRIPS],
      "groupby": [], "adhoc_filters": [HOURS_FILTER], "row_limit": 1000,
      "show_legend": False, "rich_tooltip": True, "y_axis_format": "SMART_NUMBER"},
     12, 50, f"""SELECT date_trunc('hour', pickup_at), COUNT(*)
                FROM team23.team23_taxi
                WHERE pickup_at >= '{HOURS_RANGE[0]}' AND pickup_at < '{HOURS_RANGE[1]}'
                GROUP BY 1 ORDER BY 1"""),
    ("Поездки по районам (лог. шкала)", "team23_taxi_zones", "echarts_timeseries_bar",
     {"x_axis": "borough", "metrics": [TRIPS], "groupby": [], "row_limit": 100,
      "x_axis_sort": "Поездки", "x_axis_sort_asc": False, "logAxis": True,
      "xAxisLabelRotation": 45, "show_value": True, "show_legend": False,
      "y_axis_format": ",d"},
     6, 60, f"SELECT borough, COUNT(*) FROM ({ZONES_SQL}) s GROUP BY 1 ORDER BY 2 DESC"),
    ("Топ-10 зон посадки", "team23_taxi_zones", "table",
     {"query_mode": "aggregate", "groupby": ["zone", "borough"],
      "metrics": [TRIPS, REVENUE, AVG_DIST], "timeseries_limit_metric": TRIPS,
      "order_desc": True, "row_limit": 10},
     6, 60, f"""SELECT zone, borough, COUNT(*), ROUND(SUM(amount_cents) / 100.0, 2),
                       ROUND(AVG(trip_distance), 2)
                FROM ({ZONES_SQL}) s GROUP BY 1, 2 ORDER BY 3 DESC LIMIT 10"""),
    ("Витрина team23_daily", "team23_daily", "table",
     {"query_mode": "raw", "all_columns": ["pickup_day", "trips", "revenue", "avg_distance"],
      "order_by_cols": [json.dumps(["pickup_day", True])], "row_limit": 100,
      "table_timestamp_format": "%Y-%m-%d"},
     12, 40, "SELECT pickup_day, trips, revenue, avg_distance FROM team23.team23_daily ORDER BY 1"),
]


def pg_password():
    for line in Path("~/.pgpass").expanduser().read_text().splitlines():
        host, port, db, user, password = line.split(":", 4)
        if (host, db, user) == (PG["host"], PG["dbname"], PG["user"]):
            return password
    raise SystemExit("нет пароля team23 в ~/.pgpass")


class Superset:
    def __init__(self):
        self.s = requests.Session()
        r = self.s.post(f"{URL}/api/v1/security/login", json={
            "username": USER, "password": PASSWORD, "provider": "db", "refresh": True})
        r.raise_for_status()
        self.s.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
        csrf = self.call("GET", "/api/v1/security/csrf_token/")["result"]
        self.s.headers.update({"X-CSRFToken": csrf, "Referer": URL})

    def call(self, method, path, **kw):
        r = self.s.request(method, URL + path, **kw)
        if not r.ok:
            raise SystemExit(f"{method} {path}: {r.status_code} {r.text[:500]}")
        return r.json() if r.content else {}

    def find(self, resource, col, value):
        q = f"(filters:!((col:{col},opr:eq,value:'{value}')),page_size:100)"
        return self.call("GET", f"/api/v1/{resource}/", params={"q": q})["result"]


def query_context(ds_id, viz, p):
    filters = [{"col": f["subject"], "op": f["operator"], "val": f["comparator"]}
               for f in p.get("adhoc_filters", [])]
    q = {"filters": filters, "extras": {"having": "", "where": ""},
         "row_limit": p.get("row_limit", 1000), "orderby": [], "columns": [], "metrics": []}
    if viz == "big_number_total":
        q["metrics"] = [p["metric"]]
    elif viz == "pie":
        q.update(columns=p["groupby"], metrics=[p["metric"]], orderby=[[p["metric"], False]])
    elif viz.startswith("echarts_timeseries"):
        x = {"label": p["x_axis"], "sqlExpression": p["x_axis"], "expressionType": "SQL",
             "columnType": "BASE_AXIS"}
        if "time_grain_sqla" in p:
            x["timeGrain"] = p["time_grain_sqla"]
        q.update(columns=[x], metrics=p["metrics"], orderby=[[p["metrics"][0], False]])
    elif p["query_mode"] == "aggregate":
        q.update(columns=p["groupby"], metrics=p["metrics"],
                 orderby=[[p["timeseries_limit_metric"], not p["order_desc"]]])
    else:
        q.update(columns=p["all_columns"],
                 orderby=[json.loads(c) for c in p["order_by_cols"]])
    return {"datasource": {"id": ds_id, "type": "table"}, "force": True, "queries": [q],
            "form_data": p, "result_format": "json", "result_type": "full"}


def ensure_database(api):
    uri = (f"postgresql+psycopg2://{PG['user']}:{pg_password()}"
           f"@{PG['host']}:{PG['port']}/{PG['dbname']}")
    body = {"database_name": DATABASE_NAME, "sqlalchemy_uri": uri, "expose_in_sqllab": True}
    found = api.find("database", "database_name", DATABASE_NAME)
    if found:
        api.call("PUT", f"/api/v1/database/{found[0]['id']}", json=body)
        return found[0]["id"]
    return api.call("POST", "/api/v1/database/", json=body)["id"]


def ensure_dataset(api, db_id, name, sql=None):
    body = {"database": db_id, "schema": SCHEMA, "table_name": name}
    if sql:
        body["sql"] = sql
    found = [d for d in api.find("dataset", "table_name", name) if d["schema"] == SCHEMA]
    if found:
        ds_id = found[0]["id"]
        if sql:
            api.call("PUT", f"/api/v1/dataset/{ds_id}", json={"sql": sql})
    else:
        ds_id = api.call("POST", "/api/v1/dataset/", json=body)["id"]
    api.call("PUT", f"/api/v1/dataset/{ds_id}/refresh")
    return ds_id


def drop_dashboard(api):
    for d in api.find("dashboard", "slug", DASHBOARD_SLUG):
        for c in api.call("GET", f"/api/v1/dashboard/{d['id']}/charts")["result"]:
            api.call("DELETE", f"/api/v1/chart/{c['id']}")
        api.call("DELETE", f"/api/v1/dashboard/{d['id']}")


def layout(rows):
    pos = {"DASHBOARD_VERSION_KEY": "v2",
           "ROOT_ID": {"type": "ROOT", "id": "ROOT_ID", "children": ["GRID_ID"]},
           "GRID_ID": {"type": "GRID", "id": "GRID_ID", "children": [], "parents": ["ROOT_ID"]},
           "HEADER_ID": {"type": "HEADER", "id": "HEADER_ID", "meta": {"text": DASHBOARD_TITLE}}}
    for i, row in enumerate(rows):
        row_id = f"ROW-{i}"
        pos["GRID_ID"]["children"].append(row_id)
        pos[row_id] = {"type": "ROW", "id": row_id, "children": [],
                       "parents": ["ROOT_ID", "GRID_ID"],
                       "meta": {"background": "BACKGROUND_TRANSPARENT"}}
        for chart_id, name, width, height in row:
            key = f"CHART-{chart_id}"
            pos[row_id]["children"].append(key)
            pos[key] = {"type": "CHART", "id": key, "children": [],
                        "parents": ["ROOT_ID", "GRID_ID", row_id],
                        "meta": {"chartId": chart_id, "sliceName": name,
                                 "width": width, "height": height}}
    return pos


def build(api):
    db_id = ensure_database(api)
    datasets = {
        "team23_taxi": ensure_dataset(api, db_id, "team23_taxi"),
        "team23_daily": ensure_dataset(api, db_id, "team23_daily"),
        "team23_taxi_zones": ensure_dataset(api, db_id, "team23_taxi_zones", ZONES_SQL),
    }
    print(f"База {DATABASE_NAME}: id={db_id}; датасеты: {datasets}")

    drop_dashboard(api)
    dash_id = api.call("POST", "/api/v1/dashboard/", json={
        "dashboard_title": DASHBOARD_TITLE, "slug": DASHBOARD_SLUG, "published": True})["id"]

    rows, row, used = [], [], 0
    for name, ds, viz, extra, width, height, _ in CHARTS:
        ds_id = datasets[ds]
        params = {"viz_type": viz, "datasource": f"{ds_id}__table", "adhoc_filters": [], **extra}
        chart_id = api.call("POST", "/api/v1/chart/", json={
            "slice_name": name, "viz_type": viz, "datasource_id": ds_id,
            "datasource_type": "table", "dashboards": [dash_id],
            "params": json.dumps(params, ensure_ascii=False),
            "query_context": json.dumps(query_context(ds_id, viz, params), ensure_ascii=False),
        })["id"]
        print(f"  график {chart_id}: {name} ({viz})")
        if used + width > 12:
            rows.append(row)
            row, used = [], 0
        row.append((chart_id, name, width, height))
        used += width
    rows.append(row)

    api.call("PUT", f"/api/v1/dashboard/{dash_id}", json={
        "position_json": json.dumps(layout(rows), ensure_ascii=False),
        "json_metadata": json.dumps({"color_scheme": "supersetColors", "refresh_frequency": 0}),
    })
    print(f"Дашборд {DASHBOARD_TITLE}: id={dash_id}, {URL}/superset/dashboard/{DASHBOARD_SLUG}/")


def normalize(row):
    out = []
    for v in row:
        if isinstance(v, (int, float, Decimal)):
            v = round(float(v), 2)
            v = int(v) if v.is_integer() else v
        elif isinstance(v, date):
            v = datetime.combine(v, time()) if not isinstance(v, datetime) else v
            v = v.isoformat()[:19]
        out.append(v)
    return tuple(out)


def chart_rows(api, chart):
    qc = json.loads(chart["query_context"])
    res = api.call("POST", "/api/v1/chart/data", json=qc)["result"][0]
    temporal = set(res.get("coltypes_temporal", [])) | {"pickup_at", "pickup_day"}
    rows = []
    for rec in res["data"]:
        values = []
        for col, v in rec.items():
            if col in temporal and isinstance(v, (int, float)):
                v = datetime.fromtimestamp(v / 1000, timezone.utc).replace(tzinfo=None)
            values.append(v)
        rows.append(normalize(values))
    return rows


def check(api):
    dash = api.find("dashboard", "slug", DASHBOARD_SLUG)
    if not dash:
        raise SystemExit(f"дашборд {DASHBOARD_TITLE} не найден")
    dash = api.call("GET", f"/api/v1/dashboard/{dash[0]['id']}")["result"]
    charts = {c["slice_name"]: c for c in
              api.call("GET", f"/api/v1/dashboard/{dash['id']}/charts")["result"]}
    print(f"Дашборд «{dash['dashboard_title']}» id={dash['id']}, "
          f"опубликован={dash['published']}, графиков: {len(charts)}")

    conn = psycopg2.connect(**PG)
    failed = 0
    for name, *_, sql in CHARTS:
        chart = api.call("GET", f"/api/v1/chart/{charts[name]['id']}")["result"]
        got = chart_rows(api, chart)
        with conn.cursor() as cur:
            cur.execute(sql)
            want = [normalize(r) for r in cur.fetchall()]
        ok = sorted(got, key=str) == sorted(want, key=str)
        failed += not ok
        print(f"\n[{'OK' if ok else 'FAIL'}] {name}: {len(got)} строк (Superset) / "
              f"{len(want)} строк (Cloudberry)")
        for r in got[:10]:
            print("   ", " | ".join(map(str, r)))
        if len(got) > 10:
            print(f"    ... ещё {len(got) - 10}")
        if not ok:
            print("    ожидалось:", want[:10])
    conn.close()
    print("\nПроверка пройдена" if not failed else f"\nОшибок: {failed}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    api = Superset()
    check(api) if "--check" in sys.argv else build(api)
