# WebmotorsAnalytics 0.2.1

Monitoramento de um único contador de visualizações na área autenticada da Webmotors.

## Atualização do projeto existente (Windows)

1. Encerre o monitor com Ctrl+C e aguarde o fechamento do Chrome de automação.
2. Faça um backup local do repositório e de seus arquivos privados.
3. Extraia o ZIP em uma pasta temporária. Copie seus arquivos para a raiz de
   `C:\Users\Guterman\GitHub\WebmotorsAnalytics`, substituindo os arquivos
   de código e documentação correspondentes. **Não apague a pasta existente.**
   O ZIP não contém `.git`, `.venv`, `.env`, `data/` nem `logs/`.
4. Abra o PowerShell na raiz do projeto. Se já usa a v0.2.0, basta atualizar
   os metadados do pacote instalado, sem reinstalar dependências ou recriar
   a venv:

   ```powershell
   .\.venv\Scripts\python.exe -m pip install --no-deps -e .
   .\.venv\Scripts\python.exe -m pip check
   ```

   Se preferir ativar o ambiente, use `.\.venv\Scripts\Activate.ps1`.

5. Configure o `.env` local, conforme a seção a seguir. Se o TOML anterior
   tinha personalizações, reaplique-as em `config/config.toml` mantendo a
   nova seção `[notifications]`.
6. Execute os testes e depois o monitor:

   ```powershell
   .\.venv\Scripts\python.exe -m pytest -q
   .\.venv\Scripts\python.exe main.py
   ```

Para uma instalação do zero: Python 3.11 ou superior (o projeto usa 3.14.10
em `.python-version`), Google Chrome, `python -m venv .venv`, instalação
com `.\.venv\Scripts\python.exe -m pip install -e ".[dev]"` e os comandos
de teste e execução acima. Não compartilhe o mesmo perfil do Chrome entre processos.

## Notificações

Crie um `.env` se ele ainda não existir:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

Copie apenas os valores abaixo do `.env` do MonitorHU, localmente. Não
copie matrícula, data de nascimento, cookies ou outros dados do HU.

| Variável | Finalidade |
| --- | --- |
| TELEGRAM_TOKEN | Token do bot existente |
| TELEGRAM_CHAT_ID | Chat de destino existente |
| EMAIL_CONTA | Conta Gmail remetente |
| EMAIL_SENHA | Senha de aplicativo usada no MonitorHU |
| EMAIL_DESTINO | Destinatário dos e-mails |

O arquivo `.env` do WebmotorsAnalytics é carregado por caminho absoluto
relativo ao projeto. Variáveis já definidas no ambiente têm precedência.
Nunca publique o arquivo real. O modelo `.env.example` é versionável.

Os canais são independentes em `config/config.toml`:

```toml
[notifications]
telegram_enabled = true
email_enabled = true
notify_startup = true
notify_manual_shutdown = true
```

A ausência de credenciais completas de um canal o desativa com um aviso.
O bot apenas envia mensagens (sendMessage); não usa getUpdates nem
consome comandos do bot compartilhado com o MonitorHU. O e-mail usa
SMTP_SSL do Gmail, porta 465. Os alertas de alteração usam ambos os
canais a cada mudança válida, incluindo diminuições. Sem referência anterior,
a primeira leitura apenas estabelece o contador inicial para esses alertas. A mensagem informa valor anterior,
atual, variação e hora de detecção.

### Início e encerramento (v0.2.1)

- Somente Telegram para estes dois eventos; as notificações de variação
  continuam usando os canais configurados.
- Início: uma tentativa após a primeira leitura válida da execução,
  mesmo quando o valor é igual ao salvo no histórico. Se houve mudança
  desde a sessão anterior, o alerta de variação também é enviado.
- Encerramento: uma tentativa ao pressionar Ctrl+C, com último contador,
  variação líquida em relação à primeira leitura desta execução e duração
  monotônica desde essa leitura, incluindo eventuais esperas de reconexão.
- Ctrl+C antes da primeira leitura: mensagem de cancelamento sem contador
  ou variação, com duração da fase de inicialização. Um valor histórico
  não é apresentado como leitura atual.
- Os dois eventos podem ser desligados individualmente no TOML; as
  opções omitidas assumem `true` para manter compatibilidade com 0.2.0.
  `telegram_enabled = false` desativa todos os alertas Telegram.
- Não há notificações de encerramento manual por falha fatal,
  autenticação recusada ou encerramento forçado. Aperte Ctrl+C uma vez
  e aguarde a tentativa de envio e o fechamento do navegador; desligamento
  abrupto, nova interrupção ou falha de rede podem impedir a entrega.

A API/SMTP aceitar a mensagem não comprova leitura ou entrega final.
Falhas de envio são registradas independentemente e não interrompem
a coleta. Não há fila persistente nem retry automático: se o programa
cair entre a gravação do evento e o envio, ou se o serviço falhar, o
alerta pode não chegar. O histórico, porém, continua válido.

## Monitoramento e saída

- A frequência nominal continua em 60 s, com mínimo configurável de 30 s.
- O agendador monotônico preserva a cadência e evita rajadas.
- Após a inicialização, leituras iguais não escrevem no console nem no
  histórico. A referência inicial, mudanças e problemas continuam visíveis.
- O log técnico `logs/monitor.log` mantém data e hora completas, rotação,
  mensagens de diagnóstico e resultados das tentativas de envio. As
  confirmações de envio não são repetidas no console.
- O login é manual quando necessário. O perfil dedicado local do Chrome
  permanece em `data/browser_profile`; o pacote não inclui esse perfil.

## Histórico compacto e recuperação

O histórico continua no mesmo caminho: `data/historico_visitas.txt`.
O formato novo grava a data e o deslocamento UTC apenas ao iniciar um
novo grupo de eventos; cada linha seguinte contém hora, valor atual e
variação. Exemplo ilustrativo:

```text
# WebmotorsAnalytics history v2
# Date and UTC offset; Time | Views | Delta

2026-12-25 -03:00
10:40:25 | 43 | -
13:23:25 | 44 | +1
15:42:25 | 46 | +2

2026-12-26 -03:00
08:12:25 | 49 | +3
```

Em dias sem eventos não haverá cabeçalho nem entrada. Cada mudança
é persistida antes de notificar. O dado de referência inicial só é
gravado se não existe leitura anterior válida. O histórico é a fonte
persistente do último contador: uma nova execução recupera o valor
anterior, detecta eventuais mudanças durante a interrupção e não
notifica novamente se o número não mudou.

Não é feita compactação retroativa automática: o histórico existente
é preservado, byte a byte, e o novo formato é acrescentado quando
ocorrer o primeiro evento. O leitor tolera cabeçalhos, separadores,
linhas vazias, registros ISO v1, brasileiros legados e o formato
agrupado v2, inclusive misturados. Linhas inválidas são ignoradas
com aviso sem conteúdo pessoal. A última observação histórica é a
última amostra gravada (não necessariamente a última consulta igual).
As horas legadas sem fuso são interpretadas no fuso local.

Se ainda houver um histórico separado na raiz, o migrador antigo
continua disponível e aceita destino misto. Execute somente com o
monitor parado. Ele mantém a origem, não sobrescreve backups existentes
e reescreve o resultado da mesclagem em ISO v1 para preservar as
amostras importadas; as próximas alterações voltam ao formato compacto.

```powershell
python .\scripts\migrate_legacy_history.py `
  --source .\historico_visitas.txt `
  --destination .\data\historico_visitas.txt
```

## Seletor do contador

O XPath existente identifica o contador de visitas do fragmento fornecido.
Se houver mais de um anúncio, restrinja `monitor.views_xpath` ao
contêiner do anúncio escolhido. O programa recusa zero ou múltiplos
resultados e não substitui o último contador por erro ou zero artificial.

## Verificações

```powershell
python -m pytest -v
python -m ruff check .
python -m ruff format --check .
python -m pip check
```

Testes de notificações usam mocks de HTTP e SMTP, sem credenciais
reais. Os testes da coleta simulam o navegador; a homologação em
Chrome autenticado e o envio real dependem do ambiente local.

## Limitações

- Um único contador; não identifica o anúncio automaticamente.
- A autenticação é detectada por heurística da URL.
- Falhas fatais do WebDriver encerram o processo.
- Mudanças são detectadas entre consultas; o instante exato do evento
  na Webmotors não é conhecido.
- Não execute instâncias simultâneas usando o mesmo histórico ou perfil.
- Sem SQLite, dashboard, fila de notificações ou retry automático.
