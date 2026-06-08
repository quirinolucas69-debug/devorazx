# DEVORA — Plataforma de Ensino Digital

> Aprenda. Evolua. Domine.

Flask + SQLite · Design SaaS · Dark mode · Mobile-first

---

## Credenciais de acesso (demo)

| Perfil      | E-mail                  | Senha      |
|-------------|-------------------------|------------|
| Admin       | admin@devora.com        | admin123   |
| Professor   | carlos@devora.com       | prof123    |
| Aluno       | ana@devora.com          | aluno123   |

---

## Setup

```bash
# 1. Instalar dependências
pip install -r requirements.txt

# 2. Rodar
python app.py
# → http://localhost:5000
```

O banco `devora.db` é criado automaticamente com dados de exemplo.

---

## Estrutura

```
devora/
├── app.py                  # Flask backend (rotas, DB, auth)
├── devora.db               # SQLite (criado automaticamente)
├── requirements.txt
├── static/
│   └── img/                # Imagens (aluno.png, professor.png…)
└── templates/
    ├── base.html           # Layout base + tela de carregamento
    ├── index.html          # Home
    ├── login.html          # Seleção de perfil
    ├── login_aluno.html
    ├── login_professor.html
    ├── login_admin.html
    ├── cadastro.html
    ├── cursos.html         # Catálogo
    ├── curso_detalhe.html  # Detalhe com sidebar
    ├── aula.html           # Player de aula
    ├── dashboard_aluno.html
    ├── dashboard_professor.html
    ├── admin.html          # Painel admin completo
    ├── prova.html
    ├── resultado_prova.html
    ├── diploma.html        # Certificado (imprimível)
    ├── mensagens.html
    ├── prof_alunos.html
    ├── prof_presenca.html
    ├── prof_provas.html
    ├── prof_mensagem.html
    └── 404.html
```

---

## Funcionalidades

- **Tela de carregamento** — animação DEVORA em fundo preto ao carregar cada página
- **Autenticação** por perfil (aluno / professor / admin)
- **Cursos** com módulos, aulas em vídeo e texto, progresso automático
- **Provas** com questões de múltipla escolha e correção automática
- **Diplomas** digitais gerados automaticamente (imprimíveis em PDF)
- **Presença** lançada pelo professor por data
- **Mensagens** diretas entre professor e aluno
- **Admin panel** com CRUD via API JSON (cursos, colaboradores, alunos)
- **Design SaaS** — glassmorphism, grid animado, dark mode, mobile-first

---

## API Admin (autenticado)

| Método | Endpoint                        | Ação                  |
|--------|---------------------------------|-----------------------|
| POST   | `/admin/api/cursos`             | Criar curso           |
| PUT    | `/admin/api/cursos/<id>`        | Editar curso          |
| DELETE | `/admin/api/cursos/<id>`        | Remover curso         |
| POST   | `/admin/api/colabs`             | Criar colaborador     |
| DELETE | `/admin/api/colabs/<id>`        | Remover colaborador   |
| DELETE | `/admin/api/alunos/<id>`        | Remover aluno         |
| GET    | `/admin/api/cursos/<id>/estrutura` | Estrutura completa |
| GET    | `/api/cursos`                   | Cursos públicos       |
