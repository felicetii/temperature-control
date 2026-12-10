from __future__ import annotations

from datetime import date, datetime, time, timedelta
import io

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from database.db import audit, connect, init_db, row, rows
from services.alert_service import refresh_equipment_alerts
from services.demo_data import seed_demo_data
from services.import_service import normalize_measurement_columns, parse_measurement_date
from services.report_service import format_measurement_report
from services.temperature_rules import missing_scheduled_dates

st.set_page_config(
    page_title="Temperature Control",
    page_icon="🌡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------- Identidade visual ----------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');

/* A paleta de superfícies e textos vem do tema ativo do Streamlit.
   Este CSS cuida apenas de tipografia, espaçamento e acabamento. */
html, body, [class*="css"] { font-family:'DM Sans',sans-serif; }
.stApp { background: transparent; }
header[data-testid="stHeader"],
div[data-testid="stToolbar"] {
    background: transparent !important;
    box-shadow: none !important;
}
.block-container { padding-top:1.7rem; padding-bottom:3rem; max-width:1440px; }
h1,h2,h3 {
    font-family:'Manrope',sans-serif !important;
    letter-spacing:-.035em;
}
h1 { font-size:2.15rem !important; font-weight:800 !important; }
h2 { font-size:1.42rem !important; font-weight:700 !important; }
h3 { font-size:1.08rem !important; font-weight:700 !important; }
[data-testid="stSidebar"] [data-testid="stRadio"] label { padding:.45rem .3rem; }
[data-testid="stDeployButton"] { display:none !important; }
header[data-testid="stHeader"] {
    background: transparent !important;
}
div[data-testid="stToolbar"] {
    background: transparent !important;
}
div[data-testid="stMetric"] {
    border-radius:14px;
    padding:17px 18px;
    box-shadow:0 3px 14px rgba(20,40,75,.035);
}
div[data-testid="stMetricLabel"] p { font-size:.82rem; }
div[data-testid="stMetricValue"] { font-family:'Manrope',sans-serif; }
.stButton>button, .stDownloadButton>button {
    border-radius:9px;
    font-weight:600;
    min-height:2.6rem;
}
.stTextInput input, .stNumberInput input,
.stDateInput input, .stTimeInput input { border-radius:8px; }
div[data-testid="stForm"] {
    padding:1.1rem 1.1rem .5rem;
    border-radius:14px;
}
div[data-testid="stAlert"] { border-radius:10px; }
.tc-card {
    border:1px solid currentColor;
    border-radius:14px;
    padding:16px 18px;
}
.tc-muted { font-size:.88rem; opacity:.72; }
.tc-eyebrow {
    text-transform:uppercase;
    font-size:.72rem;
    font-weight:700;
    letter-spacing:.09em;
    opacity:.72;
}
.tc-badge {
    display:inline-block;
    border-radius:20px;
    padding:4px 9px;
    font-size:.75rem;
    font-weight:700;
}
hr { opacity:.18; }
</style>
""", unsafe_allow_html=True)

init_db()
seed_demo_data()


def df_from(query: str, params: tuple = ()) -> pd.DataFrame:
    return pd.DataFrame([dict(item) for item in rows(query, params)])


def equipment_options():
    items = rows("SELECT id,code,name FROM equipment ORDER BY code")
    return {f"{item['code']} · {item['name']}": item["id"] for item in items}


def equipment_by_id(equipment_id: int):
    return row("SELECT * FROM equipment WHERE id=?", (equipment_id,))


def log_event(entity: str, entity_id: int | None, action: str,
              before=None, after=None, details: str = ""):
    audit(entity, entity_id, action, before, after, details)


def get_missing_summary():
    result = []
    today = date.today()
    active = rows("SELECT * FROM equipment WHERE active=1 ORDER BY code")
    for item in active:
        dates = {
            record["measurement_date"] for record in rows(
                "SELECT measurement_date FROM measurements WHERE equipment_id=?",
                (item["id"],)
            )
        }
        missing = missing_scheduled_dates(
            dict(item), dates, today - timedelta(days=6), today
        )
        if missing:
            result.append({
                "Equipamento": f"{item['code']} · {item['name']}",
                "Último registro": max(dates) if dates else "Nunca",
                "Dias pendentes (7d)": len(missing),
                "Pendências": ", ".join(day.strftime("%d/%m") for day in missing[-3:]),
            })
    return result


def add_page_heading(title: str, subtitle: str):
    st.markdown(f"<div class='tc-eyebrow'>TEMPERATURE CONTROL / PORTFÓLIO</div>", unsafe_allow_html=True)
    st.title(title)
    st.markdown(f"<p class='tc-muted'>{subtitle}</p>", unsafe_allow_html=True)


def plot_temperature(
    data: pd.DataFrame,
    variable: str,
    title: str,
    lower: float,
    upper: float,
    trend_measurement_ids: set[int] | None = None,
):
    fig = go.Figure()
    trend_measurement_ids = trend_measurement_ids or set()
    if not data.empty:
        fig.add_trace(go.Scatter(
            x=data["measurement_date"], y=data[variable],
            mode="lines+markers", name=title,
            line=dict(width=2.8, color="#2864e8"),
            marker=dict(size=7, color="#2864e8"),
            hovertemplate="%{x|%d/%m/%Y}<br>%{y:.2f} °C<extra></extra>",
        ))

        outside = data[(data[variable] < lower) | (data[variable] > upper)]
        if not outside.empty:
            fig.add_trace(go.Scatter(
                x=outside["measurement_date"], y=outside[variable],
                mode="markers", name="Fora do limite",
                marker=dict(size=13, color="#dc3545", symbol="x",
                            line=dict(width=2, color="#ffffff")),
                hovertemplate="Fora do limite<br>%{x|%d/%m/%Y}<br>%{y:.2f} °C<extra></extra>",
            ))

        trend_points = data[data["id"].isin(trend_measurement_ids)]
        if not trend_points.empty:
            fig.add_trace(go.Scatter(
                x=trend_points["measurement_date"], y=trend_points[variable],
                mode="markers", name="Alerta de tendência",
                marker=dict(size=12, color="#e49b24", symbol="diamond",
                            line=dict(width=1.5, color="#ffffff")),
                hovertemplate="Alerta preventivo de tendência<br>%{x|%d/%m/%Y}<br>%{y:.2f} °C<extra></extra>",
            ))

    # Fundo, textos e eixos acompanham automaticamente o tema do Streamlit.
    fig.add_hrect(
        y0=lower, y1=upper, fillcolor="rgba(36,166,120,.10)",
        line_width=0, layer="below",
    )
    fig.add_hline(
        y=lower, line_dash="dash", line_color="#d28a32",
        annotation_text=f"Limite inferior {lower:.2f} °C",
    )
    fig.add_hline(
        y=upper, line_dash="dash", line_color="#d25a5a",
        annotation_text=f"Limite superior {upper:.2f} °C",
    )
    fig.update_layout(
        height=340,
        margin=dict(l=10, r=15, t=20, b=10),
        font=dict(family="DM Sans"),
        xaxis=dict(title="", showgrid=False),
        yaxis=dict(title="Temperatura (°C)", gridcolor="rgba(130,148,170,.22)"),
        legend=dict(orientation="h", y=1.12, x=0),
        hovermode="x unified",
    )
    st.plotly_chart(fig, width="stretch", theme="streamlit")


# ---------- Navegação ----------
with st.sidebar:
    st.markdown("## 🌡️ Temperature Control")
    st.caption("Monitoramento e rastreabilidade")
    st.markdown("---")
    page = st.radio(
        "NAVEGAÇÃO",
        ["Visão geral", "Equipamentos", "Medições", "Cartas-controle",
         "Alertas", "Rastreabilidade", "Relatórios"],
        label_visibility="collapsed",
    )
    st.markdown("---")
    st.markdown("**Temperature Control**")
    st.caption("Monitoramento e rastreabilidade")
    st.caption("Versão 1.0 · Ambiente local")

# ---------- Visão geral ----------
if page == "Visão geral":
    add_page_heading("Visão geral", "Acompanhe os registros, alertas e pendências de monitoramento.")
    equipment_count = row("SELECT COUNT(*) AS n FROM equipment WHERE active=1")["n"]
    today_count = row("SELECT COUNT(*) AS n FROM measurements WHERE measurement_date=?",
                      (date.today().isoformat(),))["n"]
    limit_count = row("SELECT COUNT(*) AS n FROM alerts WHERE kind='Limite' AND status!='Encerrado'")["n"]
    trend_count = row("SELECT COUNT(*) AS n FROM alerts WHERE kind='Tendência' AND status!='Encerrado'")["n"]
    missing = get_missing_summary()
    missing_count = sum(item["Dias pendentes (7d)"] for item in missing)
    c1,c2,c3,c4,c5 = st.columns(5)
    c1.metric("Equipamentos ativos", equipment_count)
    c2.metric("Registros hoje", today_count)
    c3.metric("Pendências (7 dias)", missing_count)
    c4.metric("Desvios de limite", limit_count)
    c5.metric("Tendências", trend_count)

    st.markdown("### Atenção necessária")
    left, right = st.columns([1.15, 1])
    with left:
        st.markdown("**Alertas mais recentes**")
        recent = df_from(
            """SELECT datetime(a.created_at, 'localtime') AS Data,
               e.code || ' · ' || e.name AS Equipamento,
               a.title || ' · ' || a.severity AS Alerta,
               a.status AS Situação
               FROM alerts a JOIN equipment e ON e.id=a.equipment_id
               ORDER BY a.created_at DESC, a.id DESC LIMIT 8"""
        )
        if recent.empty:
            st.info("Nenhum alerta registrado.")
        else:
            st.dataframe(
                recent, width="stretch", hide_index=True,
                column_config={
                    "Data": st.column_config.TextColumn("Data", width="medium"),
                    "Equipamento": st.column_config.TextColumn("Equipamento", width="medium"),
                    "Alerta": st.column_config.TextColumn("Alerta", width="large"),
                    "Situação": st.column_config.TextColumn("Situação", width="small"),
                },
            )
    with right:
        st.markdown("**Registros pendentes**")
        if missing:
            pending_view = pd.DataFrame(missing)[
                ["Equipamento", "Dias pendentes (7d)", "Pendências"]
            ].rename(columns={
                "Dias pendentes (7d)": "Dias pendentes",
                "Pendências": "Datas sem registro",
            })
            st.dataframe(pending_view, width="stretch", hide_index=True)
        else:
            st.success("Nenhuma pendência nos últimos sete dias.")
    st.markdown("---")
    st.caption("Indicadores calculados a partir dos registros disponíveis no sistema.")

# ---------- Equipamentos ----------
elif page == "Equipamentos":
    add_page_heading("Equipamentos", "Cadastre equipamentos e configure limites independentes para cada variável.")
    tab_new, tab_edit, tab_list = st.tabs(["Novo equipamento", "Editar cadastro", "Equipamentos cadastrados"])
    with tab_new:
        with st.form("new_equipment", clear_on_submit=True):
            c1,c2 = st.columns(2)
            code = c1.text_input("Código único", placeholder="Ex.: CAM-005")
            name = c2.text_input("Nome do equipamento", placeholder="Ex.: Câmara fria Epsilon")
            c3,c4 = st.columns(2)
            category = c3.selectbox("Categoria", ["Câmara fria", "Geladeira"])
            location = c4.text_input("Localização demonstrativa", placeholder="Ex.: Área A")
            st.markdown("**Limites da temperatura mínima (°C)**")
            c5,c6 = st.columns(2)
            min_low = c5.number_input("Limite inferior · mínima", value=-5.0, step=0.1, key="new_min_low")
            min_high = c6.number_input("Limite superior · mínima", value=-1.0, step=0.1, key="new_min_high")
            st.markdown("**Limites da temperatura máxima (°C)**")
            c7,c8 = st.columns(2)
            max_low = c7.number_input("Limite inferior · máxima", value=2.0, step=0.1, key="new_max_low")
            max_high = c8.number_input("Limite superior · máxima", value=8.0, step=0.1, key="new_max_high")
            days = st.multiselect("Dias esperados de monitoramento",
                ["Segunda","Terça","Quarta","Quinta","Sexta","Sábado","Domingo"],
                default=["Segunda","Terça","Quarta","Quinta","Sexta","Sábado","Domingo"])
            submitted = st.form_submit_button("Cadastrar equipamento", type="primary")
            if submitted:
                if not code.strip() or not name.strip():
                    st.error("Informe código e nome.")
                elif min_low > min_high or max_low > max_high:
                    st.error("O limite inferior não pode ser maior que o superior.")
                elif not days:
                    st.error("Selecione pelo menos um dia de monitoramento.")
                else:
                    weekday_map = {"Segunda":0,"Terça":1,"Quarta":2,"Quinta":3,"Sexta":4,"Sábado":5,"Domingo":6}
                    schedule = ",".join(str(weekday_map[d]) for d in days)
                    try:
                        with connect() as conn:
                            cur = conn.execute(
                                """INSERT INTO equipment(code,name,category,location,min_low,min_high,
                                   max_low,max_high,schedule_days) VALUES(?,?,?,?,?,?,?,?,?)""",
                                (code.strip().upper(),name.strip(),category,location.strip(),
                                 min_low,min_high,max_low,max_high,schedule))
                            new_id = cur.lastrowid
                            conn.commit()
                        log_event("Equipamento",new_id,"Criação",after={
                            "code":code.strip().upper(),"name":name.strip(),"category":category,
                            "min_limits":[min_low,min_high],"max_limits":[max_low,max_high]})
                        st.success("Equipamento cadastrado.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Não foi possível cadastrar. Verifique se o código já existe. Detalhe: {exc}")
    with tab_edit:
        options = equipment_options()
        if options:
            selected_label = st.selectbox("Selecione o equipamento", list(options))
            selected_id = options[selected_label]
            item = equipment_by_id(selected_id)
            with st.form("edit_equipment"):
                c1,c2 = st.columns(2)
                edit_name = c1.text_input("Nome", value=item["name"])
                edit_location = c2.text_input("Localização", value=item["location"])
                edit_category = st.selectbox("Categoria", ["Câmara fria","Geladeira"],
                    index=["Câmara fria","Geladeira"].index(item["category"]))
                a,b = st.columns(2)
                edit_min_low = a.number_input("Mínima · limite inferior",value=float(item["min_low"]),step=0.1)
                edit_min_high = b.number_input("Mínima · limite superior",value=float(item["min_high"]),step=0.1)
                c,d = st.columns(2)
                edit_max_low = c.number_input("Máxima · limite inferior",value=float(item["max_low"]),step=0.1)
                edit_max_high = d.number_input("Máxima · limite superior",value=float(item["max_high"]),step=0.1)
                active = st.checkbox("Equipamento ativo",value=bool(item["active"]))
                save = st.form_submit_button("Salvar alterações",type="primary")
                if save:
                    if not edit_name.strip() or edit_min_low>edit_min_high or edit_max_low>edit_max_high:
                        st.error("Revise o nome e os intervalos dos limites.")
                    else:
                        before = dict(item)
                        with connect() as conn:
                            conn.execute("""UPDATE equipment SET name=?,location=?,category=?,
                                min_low=?,min_high=?,max_low=?,max_high=?,active=?,updated_at=CURRENT_TIMESTAMP
                                WHERE id=?""",
                                (edit_name.strip(),edit_location.strip(),edit_category,
                                 edit_min_low,edit_min_high,edit_max_low,edit_max_high,int(active),selected_id))
                            conn.commit()
                        after = dict(equipment_by_id(selected_id))
                        log_event("Equipamento",selected_id,"Alteração",before,after)
                        refresh_equipment_alerts(selected_id)
                        st.success("Cadastro atualizado.")
                        st.rerun()
        else:
            st.info("Cadastre o primeiro equipamento para habilitar a edição.")
    with tab_list:
        listing = df_from("""SELECT code AS Código,name AS Equipamento,category AS Categoria,
            location AS Localização,min_low AS 'Mínima · inferior',min_high AS 'Mínima · superior',
            max_low AS 'Máxima · inferior',max_high AS 'Máxima · superior',
            CASE WHEN active=1 THEN 'Ativo' ELSE 'Inativo' END AS Status
            FROM equipment ORDER BY code""")
        st.dataframe(listing,width="stretch",hide_index=True)

# ---------- Medições ----------
elif page == "Medições":
    add_page_heading("Medições", "Registre temperaturas mínima e máxima ou importe dados de um arquivo CSV.")
    tab_manual, tab_edit, tab_import = st.tabs(["Novo registro", "Corrigir registro", "Importar CSV"])
    options = equipment_options()
    with tab_manual:
        if options:
            with st.form("new_measurement",clear_on_submit=True):
                selected = st.selectbox("Equipamento",list(options))
                c1,c2 = st.columns(2)
                measure_date = c1.date_input("Data da medição",value=date.today())
                measure_time = c2.time_input("Horário",value=time(8,0))
                c3,c4 = st.columns(2)
                min_temp = c3.number_input("Temperatura mínima (°C)",value=-3.0,step=0.1,format="%.2f")
                max_temp = c4.number_input("Temperatura máxima (°C)",value=5.0,step=0.1,format="%.2f")
                notes = st.text_input("Observação (opcional)")
                save = st.form_submit_button("Salvar medição",type="primary")
                if save:
                    equipment_id = options[selected]
                    if min_temp > max_temp:
                        st.error("A temperatura mínima não pode ser maior que a máxima.")
                    elif measure_date > date.today():
                        st.error("Não é permitido registrar uma medição em data futura.")
                    elif row("SELECT id FROM measurements WHERE equipment_id=? AND measurement_date=?",
                             (equipment_id,measure_date.isoformat())):
                        st.error("Já existe uma medição para este equipamento nesta data. Use a opção de correção.")
                    else:
                        with connect() as conn:
                            cur = conn.execute("""INSERT INTO measurements(equipment_id,measurement_date,
                                measurement_time,min_temp,max_temp,notes) VALUES(?,?,?,?,?,?)""",
                                (equipment_id,measure_date.isoformat(),measure_time.strftime("%H:%M"),
                                 min_temp,max_temp,notes.strip()))
                            measurement_id = cur.lastrowid
                            conn.commit()
                        after = {"equipment":selected,"date":measure_date.isoformat(),
                                 "time":measure_time.strftime("%H:%M"),"min_temp":min_temp,
                                 "max_temp":max_temp,"notes":notes}
                        log_event("Medição",measurement_id,"Criação",after=after)
                        refresh_equipment_alerts(equipment_id)
                        st.success("Medição salva e regras de alerta atualizadas.")
                        st.rerun()
        else:
            st.warning("Cadastre um equipamento antes de registrar medições.")
    with tab_edit:
        all_measurements = df_from("""SELECT m.id,e.code || ' · ' || e.name AS equipment,
            m.measurement_date,m.measurement_time,m.min_temp,m.max_temp,m.notes
            FROM measurements m JOIN equipment e ON e.id=m.equipment_id
            ORDER BY m.measurement_date DESC,m.id DESC LIMIT 250""")
        if not all_measurements.empty:
            labels = {f"#{int(r.id)} · {r.equipment} · {r.measurement_date}":int(r.id)
                      for r in all_measurements.itertuples()}
            label = st.selectbox("Registro para correção",list(labels))
            measurement_id = labels[label]
            current = row("SELECT * FROM measurements WHERE id=?",(measurement_id,))
            with st.form("edit_measurement"):
                a,b = st.columns(2)
                e_min = a.number_input("Temperatura mínima (°C)",value=float(current["min_temp"]),step=0.1)
                e_max = b.number_input("Temperatura máxima (°C)",value=float(current["max_temp"]),step=0.1)
                e_notes = st.text_input("Observação",value=current["notes"])
                update = st.form_submit_button("Salvar correção",type="primary")
                if update:
                    if e_min>e_max:
                        st.error("Temperatura mínima não pode superar a máxima.")
                    else:
                        before = dict(current)
                        with connect() as conn:
                            conn.execute("""UPDATE measurements SET min_temp=?,max_temp=?,notes=?,
                                updated_at=CURRENT_TIMESTAMP WHERE id=?""",
                                (e_min,e_max,e_notes,measurement_id))
                            conn.commit()
                        after = dict(row("SELECT * FROM measurements WHERE id=?",(measurement_id,)))
                        log_event("Medição",measurement_id,"Correção",before,after)
                        refresh_equipment_alerts(current["equipment_id"])
                        st.success("Registro corrigido. O histórico da alteração foi preservado.")
                        st.rerun()
        else:
            st.info("Ainda não existem medições.")
    with tab_import:
        st.markdown(
            "O arquivo deve conter **codigo_equipamento, data_medicao, horario, "
            "temperatura_minima e temperatura_maxima**. A coluna **observacoes** é opcional."
        )
        uploaded = st.file_uploader("Arquivo CSV",type=["csv"])
        st.download_button("Baixar modelo CSV",
            data=(pd.read_csv("sample_data/modelo_importacao.csv").to_csv(index=False)).encode("utf-8-sig"),
            file_name="modelo_importacao_temperature_control.csv",mime="text/csv")
        if uploaded:
            try:
                imported = normalize_measurement_columns(pd.read_csv(uploaded))

                required = {
                    "equipment_code", "measurement_date", "measurement_time",
                    "min_temp", "max_temp"
                }
                missing_cols = required-set(imported.columns)
                if missing_cols:
                    missing_labels = {
                        "equipment_code": "codigo_equipamento",
                        "measurement_date": "data_medicao",
                        "measurement_time": "horario",
                        "min_temp": "temperatura_minima",
                        "max_temp": "temperatura_maxima",
                    }
                    missing_text = ", ".join(
                        missing_labels[column] for column in sorted(missing_cols)
                    )
                    st.error("Colunas obrigatórias ausentes: " + missing_text)
                else:
                    preview = imported.rename(columns={
                        "equipment_code": "Código do equipamento",
                        "measurement_date": "Data da medição",
                        "measurement_time": "Horário",
                        "min_temp": "Temperatura mínima (°C)",
                        "max_temp": "Temperatura máxima (°C)",
                        "notes": "Observações",
                    })
                    st.dataframe(preview.head(20),width="stretch",hide_index=True)
                    if st.button("Validar e importar arquivo",type="primary"):
                        known = {r["code"]:r["id"] for r in rows("SELECT id,code FROM equipment")}
                        inserted, skipped, errors = 0,0,[]
                        affected = set()
                        for index, record in imported.iterrows():
                            try:
                                code = str(record["equipment_code"]).strip().upper()
                                if code not in known:
                                    raise ValueError(f"Equipamento desconhecido: {code}")
                                day = pd.to_datetime(record["measurement_date"],errors="raise").date()
                                if day > date.today():
                                    raise ValueError("Data futura não permitida")
                                minimum = float(record["min_temp"]); maximum = float(record["max_temp"])
                                if minimum>maximum:
                                    raise ValueError("Temperatura mínima maior que a máxima")
                                with connect() as conn:
                                    cur = conn.execute("""INSERT OR IGNORE INTO measurements
                                        (equipment_id,measurement_date,measurement_time,min_temp,max_temp,notes)
                                        VALUES(?,?,?,?,?,?)""",
                                        (known[code],day.isoformat(),str(record["measurement_time"])[:5],
                                         minimum,maximum,str(record.get("notes",""))))
                                    conn.commit()
                                    if cur.rowcount:
                                        inserted += 1; affected.add(known[code])
                                        log_event("Medição",cur.lastrowid,"Importação CSV",
                                            after={"equipment":code,"date":day.isoformat(),
                                                   "min_temp":minimum,"max_temp":maximum})
                                    else:
                                        skipped += 1
                            except Exception as exc:
                                errors.append(f"Linha {index+2}: {exc}")
                        for equipment_id in affected:
                            refresh_equipment_alerts(equipment_id)
                        st.success(f"Importação concluída: {inserted} inserido(s), {skipped} duplicado(s) ignorado(s), {len(errors)} erro(s).")
                        if errors:
                            st.error("\n".join(errors[:20]))
            except Exception as exc:
                st.error(f"Não foi possível ler o CSV: {exc}")

# ---------- Cartas-controle ----------
elif page == "Cartas-controle":
    add_page_heading("Cartas-controle", "Acompanhe separadamente o histórico de temperatura mínima e máxima.")
    options = equipment_options()
    if options:
        selected = st.selectbox("Equipamento",list(options))
        equipment_id = options[selected]
        item = equipment_by_id(equipment_id)
        period = st.selectbox("Período",["Últimos 30 dias","Últimos 90 dias","Todo o histórico"])
        start = None if period=="Todo o histórico" else (
            date.today()-timedelta(days=30 if period=="Últimos 30 dias" else 90)).isoformat()
        query = "SELECT * FROM measurements WHERE equipment_id=?"
        params = (equipment_id,)
        if start:
            query += " AND measurement_date>=?"
            params = (equipment_id,start)
        query += " ORDER BY measurement_date"
        data = df_from(query,params)
        trend_alert_rows = rows(
            "SELECT measurement_id, variable FROM alerts WHERE equipment_id=? AND kind='Tendência'",
            (equipment_id,),
        )
        min_trend_ids = {
            int(alert["measurement_id"]) for alert in trend_alert_rows
            if alert["variable"] == "min_temp"
        }
        max_trend_ids = {
            int(alert["measurement_id"]) for alert in trend_alert_rows
            if alert["variable"] == "max_temp"
        }
        st.markdown(f"**{item['code']} · {item['name']}**")
        if data.empty:
            st.info("Não há medições no período selecionado.")
        else:
            col1,col2 = st.columns(2)
            with col1:
                st.markdown("#### Temperatura mínima")
                plot_temperature(
                    data, "min_temp", "Mínima", item["min_low"], item["min_high"],
                    min_trend_ids,
                )
                st.caption(f"Faixa configurada: {item['min_low']:.2f} a {item['min_high']:.2f} °C")
            with col2:
                st.markdown("#### Temperatura máxima")
                plot_temperature(
                    data, "max_temp", "Máxima", item["max_low"], item["max_high"],
                    max_trend_ids,
                )
                st.caption(f"Faixa configurada: {item['max_low']:.2f} a {item['max_high']:.2f} °C")
            st.markdown("### Histórico de medições")
            view = data[["measurement_date","measurement_time","min_temp","max_temp","notes"]].copy()
            view.columns = ["Data","Horário","Mínima (°C)","Máxima (°C)","Observação"]
            st.dataframe(view,width="stretch",hide_index=True)
    else:
        st.warning("Cadastre um equipamento primeiro.")

# ---------- Alertas ----------
elif page == "Alertas":
    add_page_heading("Central de alertas", "Consulte desvios de limites e sinais preventivos de tendência.")
    col1,col2 = st.columns(2)
    kind_filter = col1.selectbox("Tipo",["Todos","Limite","Tendência"])
    status_filter = col2.selectbox("Situação",["Todas","Pendente","Em acompanhamento","Encerrado"])
    sql = """SELECT a.*,e.code,e.name FROM alerts a JOIN equipment e ON e.id=a.equipment_id WHERE 1=1"""
    params=[]
    if kind_filter!="Todos":
        sql+=" AND a.kind=?"; params.append(kind_filter)
    if status_filter!="Todas":
        sql+=" AND a.status=?"; params.append(status_filter)
    sql+=" ORDER BY a.created_at DESC,a.id DESC"
    alerts = df_from(sql,tuple(params))
    if alerts.empty:
        st.success("Nenhum alerta para os filtros selecionados.")
    else:
        display = alerts[["id","created_at","code","name","kind","title","severity","status"]].copy()
        display["created_at"] = pd.to_datetime(
            display["created_at"], utc=True
        ).dt.tz_convert("America/Sao_Paulo").dt.strftime("%d/%m/%Y %H:%M")
        display["equipment"] = display["code"] + " · " + display["name"]
        display["alert"] = display["title"] + " · " + display["severity"]
        display = display[["id","created_at","equipment","kind","alert","status"]]
        display.columns=["ID","Criado em","Equipamento","Tipo","Alerta","Situação"]
        st.dataframe(display,width="stretch",hide_index=True)
        selected_id = st.selectbox("Atualizar acompanhamento do alerta",alerts["id"].astype(int).tolist())
        selected_alert = row("SELECT * FROM alerts WHERE id=?",(int(selected_id),))
        with st.form("update_alert"):
            new_status = st.selectbox("Situação",["Pendente","Em acompanhamento","Encerrado"],
                index=["Pendente","Em acompanhamento","Encerrado"].index(selected_alert["status"]))
            observation = st.text_area("Observação de acompanhamento",value=selected_alert["observation"])
            save_alert = st.form_submit_button("Atualizar alerta",type="primary")
            if save_alert:
                before=dict(selected_alert)
                with connect() as conn:
                    conn.execute("UPDATE alerts SET status=?,observation=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                                 (new_status,observation,int(selected_id)))
                    conn.commit()
                after=dict(row("SELECT * FROM alerts WHERE id=?",(int(selected_id),)))
                log_event("Alerta",int(selected_id),"Atualização",before,after)
                st.success("Acompanhamento atualizado.")
                st.rerun()
    st.caption("Os alertas sinalizam condições para avaliação. A análise da ocorrência e a definição das ações dependem do contexto do processo.")

# ---------- Rastreabilidade ----------
elif page == "Rastreabilidade":
    add_page_heading("Rastreabilidade", "Consulte eventos de criação, correção, importação e atualização.")
    action_filter = st.selectbox("Tipo de evento",["Todos","Criação","Correção","Importação CSV","Alteração","Atualização","Carga demonstrativa"])
    audit_sql = "SELECT datetime(created_at, 'localtime') AS Data,entity AS Entidade,entity_id AS ID,action AS Ação,details AS Detalhes,before_json AS 'Antes',after_json AS 'Depois' FROM audit_log"
    audit_params=()
    if action_filter!="Todos":
        audit_sql+=" WHERE action LIKE ?"; audit_params=(f"%{action_filter}%",)
    audit_sql+=" ORDER BY id DESC LIMIT 500"
    history = df_from(audit_sql,audit_params)
    if history.empty:
        st.info("Ainda não há eventos.")
    else:
        st.dataframe(history,width="stretch",hide_index=True)
        st.download_button("Exportar histórico de auditoria",
            data=history.to_csv(index=False).encode("utf-8-sig"),
            file_name="temperature_control_auditoria.csv",mime="text/csv")

# ---------- Relatórios ----------
elif page == "Relatórios":
    add_page_heading("Relatórios e exportação", "Consulte, filtre e exporte o histórico de temperaturas.")
    equipment = st.selectbox("Equipamento",["Todos"]+list(equipment_options()))
    col1,col2=st.columns(2)
    start_date=col1.date_input("Data inicial",value=date.today()-timedelta(days=30))
    end_date=col2.date_input("Data final",value=date.today())
    if start_date>end_date:
        st.error("A data inicial não pode ser posterior à data final.")
    else:
        sql="""SELECT e.code AS equipment_code,e.name AS equipment_name,m.measurement_date,
            m.measurement_time,m.min_temp,m.max_temp,m.notes
            FROM measurements m JOIN equipment e ON e.id=m.equipment_id
            WHERE m.measurement_date BETWEEN ? AND ?"""
        params=[start_date.isoformat(),end_date.isoformat()]
        if equipment!="Todos":
            code=equipment.split(" · ")[0]
            sql+=" AND e.code=?"; params.append(code)
        sql+=" ORDER BY m.measurement_date,e.code"
        report=df_from(sql,tuple(params))
        report = report.rename(columns={
            "equipment_code": "Código",
            "equipment_name": "Equipamento",
            "measurement_date": "Data da medição",
            "measurement_time": "Horário",
            "min_temp": "Temperatura mínima (°C)",
            "max_temp": "Temperatura máxima (°C)",
            "notes": "Observações",
        })
        if not report.empty:
            report["Data da medição"] = pd.to_datetime(
                report["Data da medição"]
            ).dt.strftime("%d/%m/%Y")
        st.metric("Registros encontrados",len(report))
        st.dataframe(report,width="stretch",hide_index=True)
        st.download_button("Baixar relatório CSV",
            data=report.to_csv(index=False).encode("utf-8-sig"),
            file_name="relatorio_temperature_control.csv",mime="text/csv",
            disabled=report.empty)
        st.caption("Relatório consolidado dos registros do período selecionado.")

st.markdown("---")
st.markdown(
    "<div style='display:flex;justify-content:space-between;gap:1rem;flex-wrap:wrap;opacity:.65;font-size:.78rem'>"
    "<span>Temperature Control · Monitoramento e rastreabilidade</span>"
    "<span>Projeto independente</span></div>",
    unsafe_allow_html=True,
)

