"""Illinois CPA exam pass rates by school, 2012–2025 — Vizro dashboard.

Run:
    pip install -r requirements.txt
    python app.py
Then open http://127.0.0.1:8050

Data: data/cpa_section_results_long.csv — one row per school × year × exam section:
Illinois schools 2012–2025, plus 14 selected schools outside Illinois whose candidates
sat in Illinois, 2020–2025 (see README.md).
Pass rate = sections passed ÷ sections attempted.
"""
from pathlib import Path

import pandas as pd
import plotly.express as px
import vizro.models as vm
import vizro.plotly.express as vpx  # noqa: F401  (keeps vizro's plotly theme registered)
from vizro import Vizro
from vizro.figures import kpi_card
from vizro.models.types import capture
from vizro.tables import dash_ag_grid

DATA_DIR = Path(__file__).parent / "data"
df = pd.read_csv(DATA_DIR / "cpa_section_results_long.csv")

SECTION_ORDER = ["AUD", "BEC", "FAR", "REG", "BAR", "ISC", "TCP"]
GROUP_COLORS = {"Illinois public": "#2E6FD8", "Illinois private": "#E0803A",
                "Outside Illinois": "#2BA57A", "All Illinois": "#8A8F98"}
GROUP_ORDER = ["Illinois public", "Illinois private", "Outside Illinois"]
YEAR_MIN, YEAR_MAX = int(df.year.min()), int(df.year.max())


def _rate(frame: pd.DataFrame) -> float:
    taken = frame["taken"].sum()
    return 100 * frame["passed"].sum() / taken if taken else float("nan")


def _agg(frame: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    out = frame.groupby(by, as_index=False)[["passed", "failed", "taken"]].sum()
    out["pass_rate"] = (100 * out.passed / out.taken).round(1)
    return out


# ---------------------------------------------------------------- custom charts
@capture("figure")
def pass_rate_kpi(data_frame: pd.DataFrame, group: str = "All Illinois", title: str = "Pass rate"):
    """KPI card: pass rate (sections passed ÷ attempted) for a group; "All Illinois" = every Illinois school."""
    if group == "All Illinois":
        frame = data_frame[data_frame.location == "Illinois"]
    else:
        frame = data_frame[data_frame.group == group]
    value = _rate(frame)
    no_data = value != value  # NaN
    return kpi_card(
        data_frame=pd.DataFrame({"pass_rate": [0.0 if no_data else value]}),
        value_column="pass_rate",
        agg_func="sum",
        value_format="No data for this selection" if no_data else "{value:.1f}%",
        title=title,
        icon="school",
    )()


@capture("graph")
def sector_trend(data_frame: pd.DataFrame):
    """Pass rate by year for Illinois public, Illinois private, all Illinois and the out-of-state schools."""
    by_group = _agg(data_frame, ["year", "group"])
    overall = _agg(data_frame[data_frame.location == "Illinois"], ["year"]).assign(group="All Illinois")
    plot = pd.concat([by_group, overall]).sort_values("year")
    fig = px.line(
        plot, x="year", y="pass_rate", color="group", markers=True,
        category_orders={"group": GROUP_ORDER + ["All Illinois"]},
        color_discrete_map=GROUP_COLORS,
        hover_data={"passed": ":,", "taken": ":,"},
        labels={"pass_rate": "Pass rate (%)", "year": "Year", "group": ""},
    )
    fig.update_traces(selector={"name": "All Illinois"}, line_dash="dash")
    fig.update_xaxes(dtick=1)
    return fig


@capture("graph")
def section_bars(data_frame: pd.DataFrame):
    """Pass rate by exam section for Illinois public, Illinois private and outside Illinois."""
    plot = _agg(data_frame, ["section", "group"])
    fig = px.bar(
        plot, x="section", y="pass_rate", color="group", barmode="group", text="pass_rate",
        category_orders={"section": [s for s in SECTION_ORDER if s in set(plot.section)], "group": GROUP_ORDER},
        color_discrete_map=GROUP_COLORS,
        hover_data={"passed": ":,", "taken": ":,"},
        labels={"pass_rate": "Pass rate (%)", "section": "Exam section", "group": ""},
    )
    fig.update_traces(texttemplate="%{text:.0f}", textposition="outside")
    fig.update_yaxes(range=[0, 105])
    return fig


@capture("graph")
def school_ranking(data_frame: pd.DataFrame, min_taken: int = 25):
    """Schools ranked by pass rate over the filtered years/sections, keeping those with enough attempts."""
    plot = _agg(data_frame, ["school", "group", "state"])
    plot = plot[plot.taken >= min_taken].sort_values("pass_rate")
    il_rate = _rate(data_frame[data_frame.location == "Illinois"])
    fig = px.bar(
        plot, x="pass_rate", y="school", color="group", orientation="h", text="pass_rate",
        category_orders={"group": GROUP_ORDER},
        color_discrete_map=GROUP_COLORS,
        hover_data={"passed": ":,", "taken": ":,", "state": True},
        labels={"pass_rate": "Pass rate (%)", "school": "", "group": ""},
        height=max(420, 22 * len(plot) + 120),
    )
    fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
    fig.update_yaxes(categoryorder="array", categoryarray=list(plot.school), tickmode="linear", automargin=True)
    fig.update_layout(bargap=0.25)
    fig.update_xaxes(range=[0, 105])
    if il_rate == il_rate:  # not NaN
        fig.add_vline(x=il_rate, line_dash="dash", line_color=GROUP_COLORS["All Illinois"],
                      annotation_text=f"All Illinois {il_rate:.1f}%", annotation_position="top")
    return fig


@capture("ag_grid")
def school_table(data_frame: pd.DataFrame, min_taken: int = 25):
    """Table of schools over the filtered selection."""
    table = _agg(data_frame, ["school", "group", "state", "level"])
    table = table[table.taken >= min_taken].sort_values("pass_rate", ascending=False)
    table.insert(0, "rank", range(1, len(table) + 1))
    table = table.rename(columns={"taken": "attempted", "pass_rate": "pass_rate_%"})
    column_defs = [
        {"field": "rank", "maxWidth": 80},
        {"field": "school", "flex": 3, "minWidth": 260},
        {"field": "group", "flex": 1.3},
        {"field": "state", "maxWidth": 90},
        {"field": "level", "flex": 1},
        {"field": "attempted", "flex": 1},
        {"field": "passed", "flex": 1},
        {"field": "failed", "flex": 1},
        {"field": "pass_rate_%", "headerName": "Pass rate (%)", "flex": 1},
    ]
    return dash_ag_grid(data_frame=table, columnDefs=column_defs,
                        dashGridOptions={"pagination": True, "paginationPageSize": 25})()


@capture("graph")
def school_trend(data_frame: pd.DataFrame):
    """Pass rate by year for the selected schools."""
    plot = _agg(data_frame, ["year", "school"]).sort_values("year")
    fig = px.line(
        plot, x="year", y="pass_rate", color="school", markers=True,
        hover_data={"passed": ":,", "taken": ":,"},
        labels={"pass_rate": "Pass rate (%)", "year": "Year", "school": ""},
    )
    fig.update_xaxes(dtick=1)
    return fig


@capture("graph")
def school_section_heatmap(data_frame: pd.DataFrame):
    """Each selected school's pass rate per section over the filtered years."""
    plot = _agg(data_frame, ["school", "section"])
    wide = plot.pivot(index="school", columns="section", values="pass_rate")
    wide = wide[[s for s in SECTION_ORDER if s in wide.columns]]
    fig = px.imshow(wide, text_auto=".0f", aspect="auto", color_continuous_scale="Blues", zmin=0, zmax=100,
                    labels={"color": "Pass rate (%)", "x": "Exam section", "y": ""})
    return fig


# ---------------------------------------------------------------- shared controls
def year_filter():
    return vm.Filter(column="year", selector=vm.Slider(min=YEAR_MIN, max=YEAR_MAX, step=1, range=True,
                                                         value=[YEAR_MIN, YEAR_MAX], title="Years",
                                                         marks={YEAR_MIN: str(YEAR_MIN), 2018: "2018", YEAR_MAX: str(YEAR_MAX)}))


def section_filter():
    return vm.Filter(column="section", selector=vm.Checklist(title="Exam sections"))


def level_filter():
    return vm.Filter(column="level", selector=vm.Checklist(title="School level"))


NOTE = vm.Text(text=(
    "Pass rate = exam sections passed ÷ sections attempted. Illinois public includes state universities and "
    "community colleges; Illinois private includes nonprofit and for-profit schools. **Outside Illinois** is 14 "
    "selected schools in IN, IA, MI, MO and WI, counting only their graduates who sat in Illinois, and only for "
    "**2020–2025**: set Years to 2020–2025 to compare like with like. BEC ran through 2023; BAR, ISC and TCP began in 2024, so pick **AUD, FAR, REG** for a "
    "like-for-like trend."
    " Source of the Data: Illinois Board of Examiners, [Exam Statistics.](https://www.ilboe.org/exam-statistics/)"
    " Dashboard Prepared By: Sharif Islam, DBA, CPA, CMA - School of Accountancy, Southern Illinois University Carbondale."
))

# ---------------------------------------------------------------- pages
overview = vm.Page(
    title="Overview",
    description="Illinois Public vs Private, and Selected Schools Outside Illinois",
    layout=vm.Grid(grid=[[0, 1, 2, 3], [0, 1, 2, 3], [4, 4, 4, 4], [4, 4, 4, 4], [4, 4, 4, 4], [4, 4, 4, 4],
                         [5, 5, 5, 5], [5, 5, 5, 5], [5, 5, 5, 5], [5, 5, 5, 5], [6, 6, 6, 6]],
                   row_min_height="80px"),
    components=[
        vm.Figure(figure=pass_rate_kpi(data_frame=df, group="All Illinois", title="All Illinois Schools")),
        vm.Figure(figure=pass_rate_kpi(data_frame=df, group="Illinois public", title="Illinois Public")),
        vm.Figure(figure=pass_rate_kpi(data_frame=df, group="Illinois private", title="Illinois Private")),
        vm.Figure(figure=pass_rate_kpi(data_frame=df, group="Outside Illinois", title="Outside Illinois (2020+)")),
        vm.Graph(figure=sector_trend(data_frame=df), title="Pass Rate by Year"),
        vm.Graph(figure=section_bars(data_frame=df), title="Pass Rate by Exam Section"),
        NOTE,
    ],
    controls=[year_filter(), section_filter(), vm.Filter(column="group", selector=vm.Checklist(title="Schools")),
              level_filter()],
)

rankings = vm.Page(
    title="School Rankings",
    description="Rank Illinois schools over any span of years",
    layout=vm.Grid(grid=[[0]] * 14 + [[1]] * 7, row_min_height="80px"),
    components=[
        vm.Graph(id="ranking_graph", figure=school_ranking(data_frame=df), title="Schools Ranked by Pass Rate"),
        vm.Table(id="ranking_table", figure=school_table(data_frame=df), title="All Ranked Schools"),
    ],
    controls=[
        year_filter(),
        section_filter(),
        vm.Filter(column="group", selector=vm.Checklist(title="Schools")),
        level_filter(),
        vm.Parameter(targets=["ranking_graph.min_taken", "ranking_table.min_taken"],
                     selector=vm.Slider(min=1, max=200, step=1, value=25,
                                        title="Minimum sections attempted",
                                        marks={1: "1", 25: "25", 50: "50", 100: "100", 200: "200"})),
    ],
)

DEFAULT_SCHOOLS = ["University of Illinois Urbana-Champaign", "DePaul University",
                   "Loyola University Chicago", "Indiana University Bloomington"]
compare = vm.Page(
    title="Compare Schools",
    description="Pick schools and compare them year by year",
    layout=vm.Grid(grid=[[0]] * 4 + [[1]] * 3),
    components=[
        vm.Graph(figure=school_trend(data_frame=df), title="Pass Rate by Year",
                 footer="Small numbers of attempts make single years swing widely; hover a point for counts."),
        vm.Graph(figure=school_section_heatmap(data_frame=df), title="Pass Rate by Section (Selected Years)"),
    ],
    controls=[
        vm.Filter(column="school", selector=vm.Dropdown(multi=True, value=DEFAULT_SCHOOLS, title="Schools")),
        year_filter(),
        section_filter(),
    ],
)

data_page = vm.Page(
    title="Data",
    description="The cleaned dataset behind every chart",
    components=[vm.Table(figure=dash_ag_grid(
        data_frame=df[["year", "school", "location", "state", "group", "sector", "level", "section", "section_name",
                       "failed", "passed", "taken", "pass_rate", "source_file"]],
        dashGridOptions={"pagination": True, "paginationPageSize": 30}),
        title="School × Year × Section Results")],
    controls=[
        vm.Filter(column="school", selector=vm.Dropdown(multi=True)),
        year_filter(),
        vm.Filter(column="location"),
        vm.Filter(column="group"),
        section_filter(),
    ],
)

dashboard = vm.Dashboard(
    title="Illinois CPA Exam Pass Rates by School, 2012–2025",
    pages=[overview, rankings, compare, data_page],
    navigation=vm.Navigation(nav_selector=vm.NavBar()),
)

app = Vizro().build(dashboard)

if __name__ == "__main__":
    app.run(debug=False)
