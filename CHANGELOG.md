# Changelog

## 0.2.1

- Notificações Telegram de início após a primeira observação válida
  e encerramento manual por Ctrl+C.
- Estado de sessão em memória com contador inicial, último contador,
  variação líquida e duração baseada em relógio monotônico.
- Cancelamento antes da primeira leitura não usa valores do histórico
  como se fossem leituras da sessão.
- Configurações independentes para os dois eventos, habilitadas por padrão.
- Testes simulados de ciclo de vida, falhas de envio, autenticação,
  persistência e interrupção durante alertas.
- Sem alterações nas dependências, credenciais, histórico ou cadência.

## 0.2.0

- Monitoramento orientado a eventos: consultas iguais não geram mensagens
  ou registros de observação.
- Histórico v2 compacto agrupado por data e deslocamento UTC; leitura
  compatível com v1 ISO e histórico legado brasileiro. O arquivo existente
  é preservado, sem migração automática destrutiva.
- Alertas independentes Telegram e e-mail Gmail/SMTP, somente quando
  o contador muda, com credenciais locais compatíveis com MonitorHU.
- Confirmação da aceitação pelos serviços e avisos sanitizados de falha.
- Terminal com horários concisos; diagnósticos completos no log rotativo.
- Testes offline para transições, recuperação, histórico e notificadores.
