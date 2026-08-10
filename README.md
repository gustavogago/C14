# DealFlow IB

Sistema web para controle de pipeline de deals de Investment Banking. O projeto
foi feito para a entrega final de C216 e cobre backend, testes, frontend,
persistencia em PostgreSQL e execucao completa por Docker Compose.

## Ideia do projeto

O DealFlow IB ajuda uma equipe de banco de investimento a acompanhar:

- clientes em coverage;
- deals de M&A, ECM, DCM e restructuring, incluindo contraparte em M&A;
- bankers alocados em cada deal;
- tarefas de execucao, prazos e status.

O dominio foi escolhido porque representa uma rotina real de Investment Banking:
acompanhar mandatos, materiais, equipe envolvida e proximas entregas.

## Tecnologias

- Backend: FastAPI
- Testes: Pytest + TestClient
- Frontend: Flask + templates HTML
- Banco de dados: PostgreSQL
- Orquestracao: Docker Compose
- Gerenciamento de dependencias: UV

## Requisitos obrigatorios atendidos

- Frontend com mais de 3 telas: dashboard, clientes, deals, detalhe do deal,
  bankers e tarefas.
- Banco com mais de 2 tabelas: `clients`, `deals`, `bankers`,
  `deal_bankers`, `execution_tasks`.
- Relacao N para 1: muitos deals pertencem a um cliente principal
  (`deals.client_id`) e M&A pode ter uma contraparte
  (`deals.counterparty_client_id`).
- Relacao N para M: deals e bankers pela tabela associativa `deal_bankers`.
- Mais de 10 operacoes REST no backend, usando GET, POST, PUT e DELETE.
- Projeto inteiro executa em containers com `docker-compose`.
- README com execucao, rotas, modelo de dados e boas praticas.

## Modelo de dados

```text
clients 1 --- N deals, como cliente principal
clients 1 --- N deals, como contraparte opcional em M&A
deals   N --- M bankers, via deal_bankers
deals   1 --- N execution_tasks
```

### Tabelas principais

- `clients`: empresas clientes e dados de coverage.
- `deals`: mandatos, tipo, estagio, valor, probabilidade, data esperada,
  cliente principal e contraparte opcional.
- `bankers`: profissionais da equipe.
- `deal_bankers`: associacao N:M entre deals e bankers.
- `execution_tasks`: tarefas de execucao vinculadas a cada deal.

## Como executar com Docker Compose

Entre na pasta do projeto:

```bash
cd projeto_final_dealflow_ib
```

Suba todos os containers:

```bash
docker compose up --build
```

Acesse:

- Frontend: http://localhost:3001
- Backend docs: http://localhost:8002/docs
- Health check: http://localhost:8002/health
- PostgreSQL local: `localhost:5434`

Para rodar em segundo plano:

```bash
docker compose up --build -d
```

Para ver logs:

```bash
docker compose logs -f backend
docker compose logs -f frontend
docker compose logs -f db
```

Para parar:

```bash
docker compose down
```

Para apagar o volume do banco e recriar tudo do zero:

```bash
docker compose down -v
docker compose up --build
```

## Gerenciamento de dependencias com UV

O projeto usa um workspace UV com um unico `uv.lock`. Os manifestos de cada
servico ficam em `backend/pyproject.toml` e `frontend/pyproject.toml`.

Caso o comando `uv` ainda nao esteja instalado:

```bash
python -m pip install uv
```

Na raiz do projeto, instale todas as dependencias de desenvolvimento:

```bash
uv sync --all-packages
```

Para adicionar ou remover uma dependencia, informe o pacote do workspace e
atualize o lockfile:

```bash
uv add --package dealflow-backend nome-do-pacote
uv remove --package dealflow-backend nome-do-pacote
uv lock
```

O Docker usa `uv sync --frozen`, portanto a imagem so e construida quando os
manifestos e o `uv.lock` estao sincronizados.

## Como rodar os testes do backend

Na raiz do projeto, sincronize o ambiente e execute o Pytest pelo UV:

```bash
uv sync --all-packages
uv run --package dealflow-backend pytest backend/tests
```

Tambem e possivel criar um container temporario e rodar os testes nele. Nesse
caso, o UV instala o grupo de desenvolvimento travado no lockfile:

```bash
docker compose run --rm backend uv run --frozen pytest
```

## Rotas do backend

| Metodo | Rota | Funcao |
| --- | --- | --- |
| GET | `/health` | Verifica se a API esta ativa |
| GET | `/api/v1/clients/` | Lista clientes |
| POST | `/api/v1/clients/` | Cria cliente |
| GET | `/api/v1/clients/{id}` | Busca cliente |
| PUT | `/api/v1/clients/{id}` | Atualiza cliente |
| DELETE | `/api/v1/clients/{id}` | Remove cliente |
| GET | `/api/v1/bankers/` | Lista bankers |
| POST | `/api/v1/bankers/` | Cria banker |
| GET | `/api/v1/bankers/{id}` | Busca banker |
| PUT | `/api/v1/bankers/{id}` | Atualiza banker |
| DELETE | `/api/v1/bankers/{id}` | Remove banker |
| GET | `/api/v1/deals/` | Lista deals |
| POST | `/api/v1/deals/` | Cria deal |
| GET | `/api/v1/deals/{id}` | Busca deal |
| PUT | `/api/v1/deals/{id}` | Atualiza deal |
| DELETE | `/api/v1/deals/{id}` | Remove deal |
| PUT | `/api/v1/deals/{deal_id}/bankers/{banker_id}` | Associa banker ao deal |
| DELETE | `/api/v1/deals/{deal_id}/bankers/{banker_id}` | Remove banker do deal |
| GET | `/api/v1/tasks/` | Lista tarefas |
| POST | `/api/v1/tasks/` | Cria tarefa |
| PUT | `/api/v1/tasks/{id}` | Atualiza tarefa |
| DELETE | `/api/v1/tasks/{id}` | Remove tarefa |
| DELETE | `/api/v1/reset` | Restaura dados de demonstracao |

## Como demonstrar no video

1. Explicar a ideia: sistema de pipeline para Investment Banking.
2. Mostrar o frontend em `http://localhost:3001`.
3. Abrir as telas de dashboard, clientes, deals, detalhe do deal, bankers e
   tarefas.
4. Criar um cliente, um deal M&A com cliente principal e contraparte, associar
   banker e criar tarefa.
5. Abrir `http://localhost:8002/docs` e mostrar as rotas GET, POST, PUT e
   DELETE.
6. Mostrar o banco no Docker e citar as tabelas principais.
7. Rodar ou mostrar os testes com
   `uv run --package dealflow-backend pytest backend/tests`.
8. Mostrar logs com `docker compose logs backend frontend db`.

## Boas praticas de uso

- Use o botao `Reset demo` no frontend para restaurar os dados de exemplo.
- Crie clientes antes de criar deals, porque cada deal pertence a um cliente
  principal. Para M&A, selecione tambem uma contraparte diferente.
- Cadastre bankers antes de associa-los aos deals.
- Use a tela de tarefas para acompanhar proximas entregas e status.
- Use o Swagger em `/docs` para testar rotas diretamente.

## Observacao para entrega

O enunciado pede GitHub publico. Depois de validar localmente, publique esta
pasta em um repositorio publico e entregue o link do video na atividade.
