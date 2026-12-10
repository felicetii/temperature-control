from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_all_navigation_pages_render_without_exceptions():
    app_path = Path(__file__).resolve().parents[1] / "app.py"
    pages = [
        "Visão geral",
        "Equipamentos",
        "Medições",
        "Cartas-controle",
        "Alertas",
        "Rastreabilidade",
        "Relatórios",
    ]

    app = AppTest.from_file(str(app_path), default_timeout=30).run()
    assert not app.exception

    for page in pages[1:]:
        app.radio[0].set_value(page)
        app.run()
        assert not app.exception, f"Falha ao renderizar a página: {page}"
