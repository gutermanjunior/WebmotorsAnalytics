# WebmotorsAnalytics

Monitoramento de um único contador de visualizações na área autenticada da Webmotors.

## Ambiente

- Python 3.14.10 (versão definida em `.python-version`)
- Google Chrome
- Selenium 4
- Windows 11 como plataforma prioritária

## Instalação em ambiente virtual existente

Ative a `.venv` já criada e execute:

```powershell
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

## Configuração

Edite `config/config.toml`. O intervalo é expresso em segundos e possui mínimo
provisório de 30 segundos. O perfil Chrome é dedicado e fica em
`data/browser_profile`.

Não abra outra instância do Chrome usando simultaneamente esse mesmo perfil.

## Execução

```powershell
python main.py
```

Na primeira execução, faça login manualmente no Chrome. O perfil dedicado
preserva cookies e dados locais enquanto a sessão permanecer válida.

## Histórico e recuperação

O arquivo `data/historico_visitas.txt` é carregado no início. A aplicação procura
de trás para frente o último registro válido e calcula a próxima variação a
partir dele, inclusive após reinicializações.

O histórico antigo do protótipo, localizado na raiz como `historico_visitas.txt`,
pode ser migrado com:

```powershell
python .\scripts\migrate_legacy_history.py `
  --source .\historico_visitas.txt `
  --destination .\data\historico_visitas.txt
```

O arquivo de origem é preservado. Como o formato antigo não contém fuso horário,
a migração atribui o fuso local do computador no momento da conversão.

## Seletor do contador

O XPath inicial reproduz o fragmento HTML fornecido, mas a página de listagem
pode conter vários anúncios. A aplicação exige exatamente um resultado; se
houver zero ou mais de um, a coleta é recusada. Antes do monitoramento real,
restrinja `monitor.views_xpath` ao contêiner do anúncio escolhido após inspecionar
o DOM autenticado.

## Verificações

```powershell
pytest -v
ruff check .
ruff format --check .
python -m pip check
```

## Limitações conhecidas desta versão

- Monitoramento de um único contador.
- Sem notificações, SQLite ou dashboard.
- A detecção de autenticação é heurística.
- Falhas fatais do WebDriver ainda encerram o processo.
- O identificador/contêiner do anúncio precisa ser confirmado no DOM real.
