# Temperature Control

![Testes automatizados](https://github.com/felicetii/temperature-control/actions/workflows/main.yml/badge.svg)

Sistema independente de monitoramento de temperaturas, cartas-controle e rastreabilidade, desenvolvido como projeto de portfólio em Python.

A aplicação reúne fluxos funcionais, banco de dados local, indicadores, gráficos e regras de acompanhamento. A versão atual utiliza uma base de demonstração e foi estruturada para evoluir com novas integrações.

## Objetivo

Demonstrar como uma necessidade operacional pode ser traduzida em requisitos e em uma aplicação de software. O projeto busca apoiar o registro estruturado das temperaturas mínima e máxima, a identificação de pendências, o acompanhamento de limites e a consulta ao histórico.

A proposta busca reduzir oportunidades de esquecimento de registros, facilitar a identificação de tendências e tornar o histórico mais acessível. Esses são benefícios esperados da solução; uma avaliação de impacto dependeria de um piloto com dados e processos reais.

## 📸 Demonstração

Confira abaixo uma prévia do dashboard do Temperature Control.

![Dashboard do Temperature Control](screenshots/dashboard.png)

## Funcionalidades

- Painel inicial com indicadores de equipamentos, registros, pendências e alertas.
- Cadastro de câmaras frias e geladeiras, com limites individuais.
- Limites independentes para temperatura mínima e máxima de cada equipamento.
- Registro diário e correção controlada de medições.
- Importação e exportação CSV.
- Dois gráficos independentes por equipamento: mínima e máxima, com destaque visual para pontos fora dos limites e pontos que originaram alertas de tendência.
- Alertas quando uma medição ultrapassa os limites cadastrados, com horários exibidos no fuso local brasileiro.
- Alerta preventivo após três aumentos consecutivos em dias seguidos (quatro medições).
- Identificação de dias programados sem registro.
- Acompanhamento de alertas e registro de observações.
- Histórico de eventos de criação, edição e importação.
- Testes automatizados das regras essenciais.
- Banco SQLite local, sem serviços pagos ou conexão externa.

## Tecnologias

- Python 3.14
- Streamlit
- SQLite
- Pandas
- Plotly
- Pytest

## Requisitos

- Windows 10 ou 11 (scripts incluídos).
- Conexão com a internet na primeira instalação para baixar bibliotecas Python.
- Aproximadamente 1 GB de espaço livre recomendado para ambiente, dependências e cache.
- Nenhum equipamento físico é necessário para explorar a base de demonstração.

## Instalação e execução no Windows

1. Extraia a pasta do projeto.
2. Dê dois cliques em **Instalar e executar.bat**.
3. Aguarde a criação do ambiente virtual e a instalação das bibliotecas.
4. O navegador abrirá a aplicação em `http://127.0.0.1:8501`.

O ambiente virtual e as bibliotecas ficam em `%LOCALAPPDATA%\\TemperatureControl\\venv`, fora da pasta sincronizada pelo OneDrive. Assim, milhares de arquivos de dependências não precisam ser sincronizados junto com o código.

Nas próximas execuções, utilize **Executar Temperature Control.bat**.

Também é possível executar manualmente no PowerShell, a partir da pasta do projeto:

```powershell
& "$env:LOCALAPPDATA\TemperatureControl\venv\Scripts\python.exe" -m streamlit run app.py
```

## Testes

Com o ambiente virtual ativado:

```powershell
python -m pytest -v
```

Os testes cobrem classificação de limites, três aumentos consecutivos, interrupção por igualdade ou lacuna de datas, identificação de dias sem registro, geração de alertas com auditoria e renderização das sete páginas da aplicação.

## Base de demonstração

Na primeira execução, o banco local recebe automaticamente equipamentos, limites e medições simuladas para que todas as telas possam ser exploradas sem configuração inicial. A aplicação cria o arquivo `temperature_control.db` na raiz do projeto.

Para reiniciar a demonstração, feche a aplicação e remova **somente** o arquivo `temperature_control.db`. Na próxima inicialização, a base demonstrativa será recriada. Essa ação apaga também registros adicionados localmente.

O arquivo `sample_data/modelo_importacao.csv` apresenta o formato esperado para importação. Os cabeçalhos estão em português: `codigo_equipamento`, `data_medicao`, `horario`, `temperatura_minima`, `temperatura_maxima` e `observacoes` (opcional).

## Regra de tendência

A regra demonstrativa identifica três aumentos estritamente consecutivos em dias corridos. Portanto, são necessárias quatro medições, por exemplo: 5,0 → 5,5 → 6,0 → 6,5 °C. Um valor igual, uma queda ou uma lacuna de data interrompe a sequência. A regra é aplicada separadamente às temperaturas mínima e máxima.

Essa regra é uma escolha de projeto para demonstração, não uma interpretação de norma técnica nem um procedimento oficial de qualquer organização.

## Estrutura

```text
Temperature-Control/
├── .streamlit/
│   └── config.toml
├── app.py
├── database/
│   └── db.py
├── services/
│   ├── alert_service.py
│   ├── demo_data.py
│   ├── import_service.py
│   ├── report_service.py
│   └── temperature_rules.py
├── tests/
│   └── test_temperature_rules.py
├── sample_data/
│   └── modelo_importacao.csv
├── requirements.txt
├── requirements-lock.txt
├── Instalar e executar.bat
├── Executar Temperature Control.bat
├── .gitignore
└── README.md
```

## Escopo da versão atual

- Aplicação executada localmente, com banco SQLite.
- Fluxos preparados para uso individual; autenticação e permissões multiusuário são evoluções futuras.
- Importação de medições por CSV; integração direta com termohigrômetros e dataloggers está prevista como evolução.
- Alertas e acompanhamento disponíveis dentro da aplicação; notificações externas ainda não fazem parte desta versão.
- Histórico de alterações registrado no banco da aplicação.
- Equipamentos, limites e medições iniciais compõem uma base de demonstração criada para apresentar as funcionalidades.

A arquitetura separa interface, regras de negócio e persistência de dados para facilitar a evolução do projeto. Uma futura utilização em rotina operacional exigiria levantamento dos requisitos do ambiente, integração dos instrumentos, avaliação dos controles e validação do fluxo com os responsáveis pelo processo.

## Próximas evoluções possíveis

- Perfis de usuário e permissões.
- Backups automatizados e restauração.
- Testes adicionais de integração e interface.
- Relatórios PDF.
- Adaptadores de importação para diferentes dataloggers, após validação de compatibilidade.
- Banco PostgreSQL para cenário multiusuário, se houver necessidade.

## Independência do projeto

Os cadastros, códigos, locais, limites e valores da base inicial foram criados exclusivamente para este projeto. O desenvolvimento não utiliza dados, telas, documentos, código ou integrações de sistemas corporativos.
