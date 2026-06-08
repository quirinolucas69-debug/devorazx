from flask import (Flask, render_template, jsonify, request,
                   redirect, url_for, session, flash)
import sqlite3, hashlib, os
from datetime import datetime
from functools import wraps
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.environ.get("DEVORA_SECRET", "devora_secret_2025_robust")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE_DIR, "devora.db")

# ── UPLOAD CONFIG ─────────────────────────────────────────────────────────────
COVERS_DIR = os.path.join(BASE_DIR, "static", "covers")
VIDEOS_DIR = os.path.join(BASE_DIR, "static", "videos")
os.makedirs(COVERS_DIR, exist_ok=True)
os.makedirs(VIDEOS_DIR, exist_ok=True)
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
ALLOWED_VIDEO_EXTENSIONS = {"mp4", "webm", "mov", "avi", "mkv"}

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def allowed_video_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_VIDEO_EXTENSIONS

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn

def criar_banco():
    conn = get_db()
    c = conn.cursor()
    c.executescript("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            senha TEXT NOT NULL,
            tipo TEXT NOT NULL DEFAULT 'aluno',
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS cursos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titulo TEXT NOT NULL,
            descricao TEXT,
            tag TEXT,
            icone TEXT DEFAULT '📚',
            cover_img TEXT DEFAULT '',
            video_filename TEXT DEFAULT '',
            nivel TEXT DEFAULT 'Iniciante',
            horas INTEGER DEFAULT 0,
            professor_id INTEGER,
            ativo INTEGER DEFAULT 1,
            pago INTEGER DEFAULT 0,
            preco REAL DEFAULT 0.0,
            chave_pix TEXT DEFAULT '',
            FOREIGN KEY (professor_id) REFERENCES usuarios(id) ON DELETE SET NULL
        );
        CREATE TABLE IF NOT EXISTS modulos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            curso_id INTEGER NOT NULL,
            titulo TEXT NOT NULL,
            ordem INTEGER DEFAULT 0,
            FOREIGN KEY (curso_id) REFERENCES cursos(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS aulas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            modulo_id INTEGER NOT NULL,
            titulo TEXT NOT NULL,
            conteudo_html TEXT DEFAULT '',
            video_url TEXT DEFAULT '',
            duracao_min INTEGER DEFAULT 10,
            ordem INTEGER DEFAULT 0,
            FOREIGN KEY (modulo_id) REFERENCES modulos(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS matriculas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            aluno_id INTEGER NOT NULL,
            curso_id INTEGER NOT NULL,
            data_matricula TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            concluido INTEGER DEFAULT 0,
            UNIQUE(aluno_id, curso_id),
            FOREIGN KEY (aluno_id) REFERENCES usuarios(id) ON DELETE CASCADE,
            FOREIGN KEY (curso_id) REFERENCES cursos(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS progresso_aula (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            aluno_id INTEGER NOT NULL,
            aula_id INTEGER NOT NULL,
            assistida_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(aluno_id, aula_id),
            FOREIGN KEY (aluno_id) REFERENCES usuarios(id) ON DELETE CASCADE,
            FOREIGN KEY (aula_id) REFERENCES aulas(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS presencas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            aluno_id INTEGER NOT NULL,
            curso_id INTEGER NOT NULL,
            data DATE NOT NULL,
            presente INTEGER DEFAULT 1,
            lancado_por INTEGER,
            UNIQUE(aluno_id, curso_id, data),
            FOREIGN KEY (aluno_id) REFERENCES usuarios(id) ON DELETE CASCADE,
            FOREIGN KEY (curso_id) REFERENCES cursos(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS provas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            curso_id INTEGER NOT NULL,
            titulo TEXT NOT NULL,
            descricao TEXT DEFAULT '',
            nota_minima REAL DEFAULT 7.0,
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (curso_id) REFERENCES cursos(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS questoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            prova_id INTEGER NOT NULL,
            enunciado TEXT NOT NULL,
            alternativa_a TEXT DEFAULT '',
            alternativa_b TEXT DEFAULT '',
            alternativa_c TEXT DEFAULT '',
            alternativa_d TEXT DEFAULT '',
            resposta_correta TEXT NOT NULL DEFAULT 'a',
            FOREIGN KEY (prova_id) REFERENCES provas(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS tentativas_prova (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            aluno_id INTEGER NOT NULL,
            prova_id INTEGER NOT NULL,
            nota REAL NOT NULL DEFAULT 0,
            respostas TEXT DEFAULT '',
            data TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (aluno_id) REFERENCES usuarios(id) ON DELETE CASCADE,
            FOREIGN KEY (prova_id) REFERENCES provas(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS mensagens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            de_id INTEGER NOT NULL,
            para_id INTEGER NOT NULL,
            curso_id INTEGER,
            assunto TEXT DEFAULT '',
            corpo TEXT NOT NULL,
            lida INTEGER DEFAULT 0,
            enviada_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (de_id) REFERENCES usuarios(id) ON DELETE CASCADE,
            FOREIGN KEY (para_id) REFERENCES usuarios(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS solicitacoes_senha (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            aluno_id INTEGER NOT NULL,
            nova_senha TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pendente',
            solicitado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            resolvido_em TIMESTAMP,
            FOREIGN KEY (aluno_id) REFERENCES usuarios(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS chamados_suporte (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            professor_id INTEGER NOT NULL,
            assunto TEXT NOT NULL,
            descricao TEXT NOT NULL,
            prioridade TEXT NOT NULL DEFAULT 'normal',
            status TEXT NOT NULL DEFAULT 'aberto',
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            resolvido_em TIMESTAMP,
            resposta TEXT DEFAULT '',
            FOREIGN KEY (professor_id) REFERENCES usuarios(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS notificacoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER NOT NULL,
            tipo TEXT NOT NULL,
            titulo TEXT NOT NULL,
            corpo TEXT DEFAULT '',
            lida INTEGER DEFAULT 0,
            link TEXT DEFAULT '',
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS certificados (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            aluno_id INTEGER NOT NULL,
            curso_id INTEGER NOT NULL,
            codigo TEXT NOT NULL UNIQUE,
            nota_final REAL,
            emitido_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(aluno_id, curso_id),
            FOREIGN KEY (aluno_id) REFERENCES usuarios(id),
            FOREIGN KEY (curso_id) REFERENCES cursos(id)
        );
        CREATE TABLE IF NOT EXISTS avaliacoes_curso (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            aluno_id INTEGER NOT NULL,
            curso_id INTEGER NOT NULL,
            nota INTEGER NOT NULL DEFAULT 5,
            comentario TEXT DEFAULT '',
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(aluno_id, curso_id),
            FOREIGN KEY (aluno_id) REFERENCES usuarios(id),
            FOREIGN KEY (curso_id) REFERENCES cursos(id)
        );
    """)

    if c.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0] == 0:
        def h(s): return hashlib.sha256(s.encode()).hexdigest()
        c.execute("INSERT INTO usuarios (nome,email,senha,tipo) VALUES (?,?,?,?)",
                  ("Administrador","admin@devora.com",h("admin123"),"admin"))
        c.execute("INSERT INTO usuarios (nome,email,senha,tipo) VALUES (?,?,?,?)",
                  ("Prof. Carlos","carlos@devora.com",h("prof123"),"professor"))
        c.execute("INSERT INTO usuarios (nome,email,senha,tipo) VALUES (?,?,?,?)",
                  ("Ana Silva","ana@devora.com",h("aluno123"),"aluno"))

    if c.execute("SELECT COUNT(*) FROM cursos").fetchone()[0] == 0:
        c.execute("INSERT INTO cursos (titulo,descricao,tag,icone,nivel,horas,professor_id) VALUES (?,?,?,?,?,?,2)",
                  ("Desenvolvimento Web","HTML, CSS, JavaScript e muito mais","Front-end","⚡","Iniciante",40))
        c.execute("INSERT INTO cursos (titulo,descricao,tag,icone,nivel,horas,professor_id) VALUES (?,?,?,?,?,?,2)",
                  ("Python para Dados","Lógica, funções e análise de dados","Back-end","🐍","Intermediário",30))

        modulos_data = [
            ("Módulo 1 — Fundamentos do HTML",[
                ("Introdução ao HTML","<h2>O que é HTML?</h2><p>HTML (<strong>HyperText Markup Language</strong>) é a linguagem padrão para criar páginas web.</p><h3>Sua primeira página</h3><pre><code>&lt;!DOCTYPE html&gt;\n&lt;html&gt;\n  &lt;head&gt;&lt;title&gt;Minha Página&lt;/title&gt;&lt;/head&gt;\n  &lt;body&gt;\n    &lt;h1&gt;Olá Mundo!&lt;/h1&gt;\n  &lt;/body&gt;\n&lt;/html&gt;</code></pre><p>Salve como <code>index.html</code> e abra no navegador!</p>","https://www.youtube.com/embed/epDCjksKMok",15),
                ("Tags essenciais","<h2>Tags mais usadas</h2><ul><li><code>&lt;h1&gt;</code>–<code>&lt;h6&gt;</code> Títulos</li><li><code>&lt;p&gt;</code> Parágrafos</li><li><code>&lt;a&gt;</code> Links</li><li><code>&lt;img&gt;</code> Imagens</li><li><code>&lt;div&gt;</code> Contêiner</li></ul>",None,20),
            ]),
            ("Módulo 2 — CSS Moderno",[
                ("Seletores e propriedades","<h2>CSS</h2><pre><code>p { color: blue; }\n.destaque { font-weight: bold; }\n#topo { background: #000; }</code></pre>",None,25),
                ("Flexbox e Grid","<h2>Flexbox</h2><pre><code>.container {\n  display: flex;\n  justify-content: center;\n  gap: 16px;\n}</code></pre><h3>Grid</h3><pre><code>.grid {\n  display: grid;\n  grid-template-columns: repeat(3,1fr);\n  gap: 20px;\n}</code></pre>",None,30),
            ]),
        ]
        for ordem,(mod_titulo,aulas) in enumerate(modulos_data,1):
            c.execute("INSERT INTO modulos (curso_id,titulo,ordem) VALUES (1,?,?)",(mod_titulo,ordem))
            mid = c.lastrowid
            for ao,(at,ah,av,adur) in enumerate(aulas,1):
                c.execute("INSERT INTO aulas (modulo_id,titulo,conteudo_html,video_url,duracao_min,ordem) VALUES (?,?,?,?,?,?)",
                          (mid,at,ah,av or "",adur,ao))

        c.execute("INSERT INTO provas (curso_id,titulo,descricao) VALUES (1,?,?)",
                  ("Avaliação Final — Desenvolvimento Web","5 questões sobre HTML e CSS"))
        prova_id = c.lastrowid
        for q in [
            ("O que significa HTML?","HyperText Markup Language","HighText Machine Language","HyperTransfer Main Language","HyperText Main Link","a"),
            ("Qual tag cria um parágrafo?","<p>","<para>","<text>","<section>","a"),
            ("Propriedade CSS para cor do texto?","color","text-color","font-color","foreground","a"),
            ("O que é Flexbox?","Sistema de layout CSS","Linguagem de script","Banco de dados","Framework JS","a"),
            ("Como adicionar classe em HTML?","class=\"nome\"","id=\"nome\"","style=\"nome\"","type=\"nome\"","a"),
        ]:
            c.execute("INSERT INTO questoes (prova_id,enunciado,alternativa_a,alternativa_b,alternativa_c,alternativa_d,resposta_correta) VALUES (?,?,?,?,?,?,?)",
                      (prova_id,*q))

        c.execute("INSERT OR IGNORE INTO matriculas (aluno_id,curso_id) VALUES (3,1)")

    conn.commit()
    conn.close()

criar_banco()

# ── MIGRATION: add cover_img if old DB ───────────────────────────────────────
def _migrate():
    conn = get_db()
    cols = [r[1] for r in conn.execute("PRAGMA table_info(cursos)").fetchall()]
    if "cover_img" not in cols:
        conn.execute("ALTER TABLE cursos ADD COLUMN cover_img TEXT DEFAULT ''")
        conn.commit()
    if "video_filename" not in cols:
        conn.execute("ALTER TABLE cursos ADD COLUMN video_filename TEXT DEFAULT ''")
        conn.commit()
    # Create solicitacoes_senha if missing (old DB)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS solicitacoes_senha (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            aluno_id INTEGER NOT NULL,
            nova_senha TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pendente',
            solicitado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            resolvido_em TIMESTAMP,
            FOREIGN KEY (aluno_id) REFERENCES usuarios(id) ON DELETE CASCADE
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS chamados_suporte (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            professor_id INTEGER NOT NULL,
            assunto TEXT NOT NULL,
            descricao TEXT NOT NULL,
            prioridade TEXT NOT NULL DEFAULT 'normal',
            status TEXT NOT NULL DEFAULT 'aberto',
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            resolvido_em TIMESTAMP,
            resposta TEXT DEFAULT '',
            FOREIGN KEY (professor_id) REFERENCES usuarios(id) ON DELETE CASCADE
        )
    """)
    # New tables (safe on old DBs)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS notificacoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER NOT NULL,
            tipo TEXT NOT NULL,
            titulo TEXT NOT NULL,
            corpo TEXT DEFAULT '',
            lida INTEGER DEFAULT 0,
            link TEXT DEFAULT '',
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE CASCADE
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS certificados (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            aluno_id INTEGER NOT NULL,
            curso_id INTEGER NOT NULL,
            codigo TEXT NOT NULL UNIQUE,
            nota_final REAL,
            emitido_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(aluno_id, curso_id),
            FOREIGN KEY (aluno_id) REFERENCES usuarios(id),
            FOREIGN KEY (curso_id) REFERENCES cursos(id)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS avaliacoes_curso (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            aluno_id INTEGER NOT NULL,
            curso_id INTEGER NOT NULL,
            nota INTEGER NOT NULL DEFAULT 5,
            comentario TEXT DEFAULT '',
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(aluno_id, curso_id),
            FOREIGN KEY (aluno_id) REFERENCES usuarios(id),
            FOREIGN KEY (curso_id) REFERENCES cursos(id)
        )
    """)
    # Column migrations (safe if already exist)
    u_cols = [r[1] for r in conn.execute("PRAGMA table_info(usuarios)").fetchall()]
    for col, defn in [("foto","TEXT DEFAULT ''"), ("bio","TEXT DEFAULT ''"),
                      ("telefone","TEXT DEFAULT ''"), ("ativo","INTEGER DEFAULT 1")]:
        if col not in u_cols:
            conn.execute(f"ALTER TABLE usuarios ADD COLUMN {col} {defn}")
    # pagamentos table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS pagamentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            aluno_id INTEGER NOT NULL,
            curso_id INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'pendente',
            comprovante TEXT DEFAULT '',
            observacao TEXT DEFAULT '',
            solicitado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            aprovado_em TIMESTAMP,
            UNIQUE(aluno_id, curso_id),
            FOREIGN KEY (aluno_id) REFERENCES usuarios(id) ON DELETE CASCADE,
            FOREIGN KEY (curso_id) REFERENCES cursos(id) ON DELETE CASCADE
        )
    """)
    # cursos payment columns migration
    c_cols = [r[1] for r in conn.execute("PRAGMA table_info(cursos)").fetchall()]
    for col, defn in [("pago","INTEGER DEFAULT 0"), ("preco","REAL DEFAULT 0.0"), ("chave_pix","TEXT DEFAULT ''")]:
        if col not in c_cols:
            conn.execute(f"ALTER TABLE cursos ADD COLUMN {col} {defn}")
    conn.commit()

    m_cols = [r[1] for r in conn.execute("PRAGMA table_info(matriculas)").fetchall()]
    if "concluido_em" not in m_cols:
        conn.execute("ALTER TABLE matriculas ADD COLUMN concluido_em TIMESTAMP")
    # Indexes
    conn.executescript("""
        CREATE INDEX IF NOT EXISTS idx_notif_usuario ON notificacoes(usuario_id, lida);
        CREATE INDEX IF NOT EXISTS idx_presencas_aluno ON presencas(aluno_id, curso_id);
        CREATE INDEX IF NOT EXISTS idx_progresso_aluno ON progresso_aula(aluno_id);
        CREATE INDEX IF NOT EXISTS idx_matriculas_aluno ON matriculas(aluno_id);
        CREATE INDEX IF NOT EXISTS idx_mensagens_para ON mensagens(para_id, lida);
    """)
    conn.commit()
    conn.close()
_migrate()

import uuid as _uuid
# ── HELPERS ──────────────────────────────────────────────────────────────────
def hash_senha(s):
    return hashlib.sha256(s.strip().encode()).hexdigest()

def notificar(usuario_id, tipo, titulo, corpo='', link=''):
    """Cria uma notificação in-app para o usuário indicado."""
    try:
        db = get_db()
        db.execute(
            "INSERT INTO notificacoes (usuario_id, tipo, titulo, corpo, link) VALUES (?,?,?,?,?)",
            (usuario_id, tipo, titulo, corpo, link)
        )
        db.commit(); db.close()
    except Exception:
        pass

def gerar_certificado(aluno_id, curso_id, nota_final):
    """Emite certificado único se ainda não existir. Retorna o código."""
    db = get_db()
    ex = db.execute("SELECT codigo FROM certificados WHERE aluno_id=? AND curso_id=?",
                    (aluno_id, curso_id)).fetchone()
    if ex:
        db.close(); return ex["codigo"]
    codigo = str(_uuid.uuid4()).upper().replace("-","")[:16]
    db.execute("INSERT OR IGNORE INTO certificados (aluno_id, curso_id, codigo, nota_final) VALUES (?,?,?,?)",
               (aluno_id, curso_id, codigo, nota_final))
    db.commit(); db.close()
    return codigo

def login_required(f):
    @wraps(f)
    def dec(*a,**kw):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*a,**kw)
    return dec

def professor_required(f):
    @wraps(f)
    def dec(*a,**kw):
        if session.get("user_tipo") not in ("professor","admin"):
            flash("Acesso restrito a professores.","error")
            return redirect(url_for("dashboard_aluno"))
        return f(*a,**kw)
    return dec

def admin_required(f):
    @wraps(f)
    def dec(*a,**kw):
        if session.get("user_tipo") != "admin":
            flash("Acesso restrito a administradores.","error")
            return redirect(url_for("login"))
        return f(*a,**kw)
    return dec

def _aluno_required(f):
    @wraps(f)
    def dec(*a,**kw):
        if session.get("user_tipo") != "aluno":
            return redirect(url_for("dashboard_professor"))
        return f(*a,**kw)
    return dec

def _redirect_by_tipo():
    t = session.get("user_tipo")
    if t == "professor": return redirect(url_for("dashboard_professor"))
    if t == "admin":     return redirect(url_for("admin_dashboard"))
    return redirect(url_for("dashboard_aluno"))

# ── ROTAS PRINCIPAIS ─────────────────────────────────────────────────────────
@app.route("/")
def index():
    db = get_db()
    cursos = db.execute("SELECT * FROM cursos WHERE ativo=1 LIMIT 6").fetchall()
    stats = {
        "alunos":     db.execute("SELECT COUNT(*) FROM usuarios WHERE tipo='aluno'").fetchone()[0],
        "cursos":     db.execute("SELECT COUNT(*) FROM cursos WHERE ativo=1").fetchone()[0],
        "satisfacao": "98%",
        "suporte":    "24/7",
    }
    db.close()
    return render_template("index.html", cursos=cursos, stats=stats)

@app.route("/login")
def login():
    if "user_id" in session:
        return _redirect_by_tipo()
    return render_template("login.html")

@app.route("/login/aluno", methods=["GET","POST"])
def login_aluno():
    erro = None
    if request.method == "POST":
        email = request.form.get("email","").strip().lower()
        senha = hash_senha(request.form.get("senha",""))
        db = get_db()
        u = db.execute("SELECT * FROM usuarios WHERE lower(email)=? AND senha=? AND tipo='aluno'",(email,senha)).fetchone()
        db.close()
        if u:
            session.clear()
            session["user_id"] = u["id"]; session["user_nome"] = u["nome"]; session["user_tipo"] = "aluno"
            return redirect(url_for("dashboard_aluno"))
        erro = "E-mail ou senha incorretos."
    return render_template("login_aluno.html", erro=erro)

@app.route("/login/professor", methods=["GET","POST"])
def login_professor():
    erro = None
    if request.method == "POST":
        email = request.form.get("email","").strip().lower()
        senha = hash_senha(request.form.get("senha",""))
        db = get_db()
        u = db.execute("SELECT * FROM usuarios WHERE lower(email)=? AND senha=? AND tipo='professor'",(email,senha)).fetchone()
        db.close()
        if u:
            session.clear()
            session["user_id"] = u["id"]; session["user_nome"] = u["nome"]; session["user_tipo"] = "professor"
            return redirect(url_for("dashboard_professor"))
        erro = "E-mail ou senha incorretos."
    return render_template("login_professor.html", erro=erro)

@app.route("/login/admin", methods=["GET","POST"])
def login_admin():
    erro = None
    if request.method == "POST":
        email = request.form.get("email","").strip().lower()
        senha = hash_senha(request.form.get("senha",""))
        db = get_db()
        u = db.execute("SELECT * FROM usuarios WHERE lower(email)=? AND senha=? AND tipo='admin'",(email,senha)).fetchone()
        db.close()
        if u:
            session.clear()
            session["user_id"] = u["id"]; session["user_nome"] = u["nome"]; session["user_tipo"] = "admin"
            return redirect(url_for("admin_dashboard"))
        erro = "Credenciais inválidas."
    return render_template("login_admin.html", erro=erro)

@app.route("/cadastro", methods=["GET","POST"])
def cadastro():
    erro = None
    if request.method == "POST":
        nome  = request.form.get("nome","").strip()
        email = request.form.get("email","").strip().lower()
        senha_raw = request.form.get("senha","")
        if not nome or not email or len(senha_raw) < 6:
            erro = "Preencha todos os campos. Senha mínima: 6 caracteres."
        else:
            db = get_db()
            try:
                db.execute("INSERT INTO usuarios (nome,email,senha,tipo) VALUES (?,?,?,'aluno')",
                           (nome,email,hash_senha(senha_raw)))
                db.commit(); db.close()
                flash("Conta criada! Faça login.","success")
                return redirect(url_for("login_aluno"))
            except Exception:
                db.close(); erro = "E-mail já cadastrado."
    return render_template("cadastro.html", erro=erro)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

# ── DASHBOARD ALUNO ──────────────────────────────────────────────────────────
@app.route("/aluno/dashboard")
@login_required
@_aluno_required
def dashboard_aluno():
    db = get_db(); uid = session["user_id"]
    matriculas = db.execute("""
        SELECT c.*, m.data_matricula, m.concluido,
            (SELECT COUNT(*) FROM aulas a JOIN modulos mo ON a.modulo_id=mo.id WHERE mo.curso_id=c.id) AS total_aulas,
            (SELECT COUNT(*) FROM progresso_aula pa JOIN aulas a ON pa.aula_id=a.id JOIN modulos mo ON a.modulo_id=mo.id
             WHERE mo.curso_id=c.id AND pa.aluno_id=:uid) AS aulas_feitas
        FROM matriculas m JOIN cursos c ON m.curso_id=c.id WHERE m.aluno_id=:uid
    """,{"uid":uid}).fetchall()
    mensagens = db.execute("""
        SELECT mg.*, u.nome AS de_nome FROM mensagens mg JOIN usuarios u ON mg.de_id=u.id
        WHERE mg.para_id=? ORDER BY mg.enviada_em DESC LIMIT 5
    """,(uid,)).fetchall()
    provas_pendentes = db.execute("""
        SELECT p.*, c.titulo AS curso_titulo FROM provas p JOIN cursos c ON p.curso_id=c.id
        JOIN matriculas m ON c.id=m.curso_id WHERE m.aluno_id=?
        AND p.id NOT IN (SELECT prova_id FROM tentativas_prova WHERE aluno_id=?)
    """,(uid,uid)).fetchall()
    db.close()
    return render_template("dashboard_aluno.html", matriculas=matriculas,
                           mensagens=mensagens, provas_pendentes=provas_pendentes)

# ── CURSOS ───────────────────────────────────────────────────────────────────
@app.route("/cursos")
def cursos():
    db = get_db()
    lista = db.execute("SELECT * FROM cursos WHERE ativo=1").fetchall()
    db.close()
    return render_template("cursos.html", cursos=lista)

@app.route("/curso/<int:cid>")
def curso_detalhe(cid):
    db = get_db()
    curso = db.execute("SELECT c.*,u.nome AS professor_nome FROM cursos c LEFT JOIN usuarios u ON c.professor_id=u.id WHERE c.id=?",(cid,)).fetchone()
    if not curso:
        db.close(); return render_template("404.html"), 404
    modulos_raw = db.execute("SELECT * FROM modulos WHERE curso_id=? ORDER BY ordem",(cid,)).fetchall()
    modulos = [{"modulo":m,"aulas":db.execute("SELECT * FROM aulas WHERE modulo_id=? ORDER BY ordem",(m["id"],)).fetchall()} for m in modulos_raw]
    total_aulas = db.execute("SELECT COUNT(*) FROM aulas a JOIN modulos mo ON a.modulo_id=mo.id WHERE mo.curso_id=?",(cid,)).fetchone()[0]
    matriculado = False
    pagamento = None
    if "user_id" in session:
        matriculado = db.execute("SELECT 1 FROM matriculas WHERE aluno_id=? AND curso_id=?",(session["user_id"],cid)).fetchone() is not None
        if not matriculado and curso["pago"]:
            pagamento = db.execute("SELECT * FROM pagamentos WHERE aluno_id=? AND curso_id=?",(session["user_id"],cid)).fetchone()
    provas = db.execute("SELECT * FROM provas WHERE curso_id=?",(cid,)).fetchall()
    db.close()
    return render_template("curso_detalhe.html", curso=curso, modulos=modulos,
                           total_aulas=total_aulas, matriculado=matriculado, provas=provas, pagamento=pagamento)

@app.route("/matricular/<int:cid>", methods=["POST"])
@login_required
def matricular(cid):
    if session.get("user_tipo") != "aluno":
        return redirect(url_for("curso_detalhe",cid=cid))
    db = get_db()
    curso = db.execute("SELECT pago FROM cursos WHERE id=?",(cid,)).fetchone()
    if curso and curso["pago"]:
        # Não deixa matricular diretamente — redireciona para pagamento
        db.close()
        return redirect(url_for("pagamento_curso", cid=cid))
    db.execute("INSERT OR IGNORE INTO matriculas (aluno_id,curso_id) VALUES (?,?)",(session["user_id"],cid))
    db.commit(); db.close()
    return redirect(url_for("aula_index",cid=cid))

# ── AULAS ────────────────────────────────────────────────────────────────────
@app.route("/curso/<int:cid>/aulas")
@login_required
def aula_index(cid):
    db = get_db(); uid = session["user_id"]
    primeira = db.execute("""
        SELECT a.id FROM aulas a JOIN modulos m ON a.modulo_id=m.id
        WHERE m.curso_id=? AND a.id NOT IN (SELECT aula_id FROM progresso_aula WHERE aluno_id=?)
        ORDER BY m.ordem,a.ordem LIMIT 1
    """,(cid,uid)).fetchone()
    if not primeira:
        primeira = db.execute("SELECT a.id FROM aulas a JOIN modulos m ON a.modulo_id=m.id WHERE m.curso_id=? ORDER BY m.ordem DESC,a.ordem DESC LIMIT 1",(cid,)).fetchone()
    db.close()
    if primeira:
        return redirect(url_for("ver_aula",cid=cid,aid=primeira["id"]))
    return redirect(url_for("curso_detalhe",cid=cid))

@app.route("/curso/<int:cid>/aula/<int:aid>")
@login_required
def ver_aula(cid, aid):
    db = get_db(); uid = session["user_id"]
    aula = db.execute("SELECT * FROM aulas WHERE id=?",(aid,)).fetchone()
    if not aula:
        db.close(); return render_template("404.html"), 404
    modulo = db.execute("SELECT * FROM modulos WHERE id=?",(aula["modulo_id"],)).fetchone()
    curso  = db.execute("SELECT * FROM cursos WHERE id=?",(cid,)).fetchone()
    db.execute("INSERT OR IGNORE INTO progresso_aula (aluno_id,aula_id) VALUES (?,?)",(uid,aid))
    db.execute("INSERT OR IGNORE INTO presencas (aluno_id,curso_id,data,presente) VALUES (?,?,date('now'),1)",(uid,cid))
    db.commit()
    todas = db.execute("SELECT a.id FROM aulas a JOIN modulos m ON a.modulo_id=m.id WHERE m.curso_id=? ORDER BY m.ordem,a.ordem",(cid,)).fetchall()
    ids = [r["id"] for r in todas]
    idx = ids.index(aid) if aid in ids else 0
    prev_id = ids[idx-1] if idx > 0 else None
    next_id = ids[idx+1] if idx < len(ids)-1 else None
    assistidas = {r["aula_id"] for r in db.execute("SELECT aula_id FROM progresso_aula WHERE aluno_id=?",(uid,)).fetchall()}
    modulos_nav = db.execute("SELECT * FROM modulos WHERE curso_id=? ORDER BY ordem",(cid,)).fetchall()
    nav = [{"modulo":m,"aulas":db.execute("SELECT * FROM aulas WHERE modulo_id=? ORDER BY ordem",(m["id"],)).fetchall()} for m in modulos_nav]
    total = len(ids); feitas = len(assistidas.intersection(set(ids))); pct = int(feitas/total*100) if total else 0
    db.close()
    return render_template("aula.html", aula=aula, modulo=modulo, curso=curso, nav=nav,
                           prev_id=prev_id, next_id=next_id, assistidas=assistidas,
                           pct=pct, total=total, feitas=feitas)

# ── PROVAS ───────────────────────────────────────────────────────────────────
@app.route("/prova/<int:pid>")
@login_required
def ver_prova(pid):
    db = get_db(); uid = session["user_id"]
    tipo = session.get("user_tipo","aluno")
    prova = db.execute("SELECT p.*,c.titulo AS curso_titulo FROM provas p JOIN cursos c ON p.curso_id=c.id WHERE p.id=?",(pid,)).fetchone()
    if not prova:
        db.close(); return render_template("404.html"), 404
    questoes  = db.execute("SELECT * FROM questoes WHERE prova_id=?",(pid,)).fetchall()
    tentativa = db.execute("SELECT * FROM tentativas_prova WHERE aluno_id=? AND prova_id=? ORDER BY data DESC LIMIT 1",(uid,pid)).fetchone()
    conteudo = db.execute("""
        SELECT a.titulo, a.descricao, m.titulo AS modulo_titulo
        FROM aulas a JOIN modulos m ON a.modulo_id=m.id
        WHERE m.curso_id=? ORDER BY m.ordem, a.ordem
    """, (prova["curso_id"],)).fetchall()
    is_preview = tipo in ("admin","professor")
    db.close()
    return render_template("prova.html", prova=prova, questoes=questoes,
                           tentativa=tentativa, conteudo=conteudo, is_preview=is_preview)

@app.route("/prova/<int:pid>/responder", methods=["POST"])
@login_required
def responder_prova(pid):
    db = get_db(); uid = session["user_id"]
    tipo = session.get("user_tipo","aluno")
    is_preview = tipo in ("admin","professor")
    questoes = db.execute("SELECT * FROM questoes WHERE prova_id=?",(pid,)).fetchall()
    total = len(questoes); acertos = 0; respostas = {}
    for q in questoes:
        resp = request.form.get(f"q{q['id']}","").strip()
        respostas[str(q["id"])] = resp
        if resp == q["resposta_correta"]: acertos += 1
    nota = round(acertos/total*10,1) if total else 0.0
    # Admin/professor: calcula nota mas não salva nem gera certificado
    if is_preview:
        db.close()
        return redirect(url_for("resultado_prova", pid=pid, preview=1, nota=nota))
    db.execute("INSERT INTO tentativas_prova (aluno_id,prova_id,nota,respostas) VALUES (?,?,?,?)",(uid,pid,nota,str(respostas)))
    db.commit()
    prova = db.execute("SELECT * FROM provas WHERE id=?",(pid,)).fetchone()
    if nota >= prova["nota_minima"]:
        td = db.execute("SELECT COUNT(DISTINCT data) FROM presencas WHERE aluno_id=? AND curso_id=?",(uid,prova["curso_id"])).fetchone()[0]
        pr = db.execute("SELECT COUNT(*) FROM presencas WHERE aluno_id=? AND curso_id=? AND presente=1",(uid,prova["curso_id"])).fetchone()[0]
        if (pr/td*100 if td else 100) >= 75:
            db.execute("UPDATE matriculas SET concluido=1, concluido_em=datetime('now') WHERE aluno_id=? AND curso_id=?",(uid,prova["curso_id"]))
            db.commit()
            # Gera certificado e notifica admin
            codigo = gerar_certificado(uid, prova["curso_id"], nota)
            aluno_nome = db.execute("SELECT nome FROM usuarios WHERE id=?",(uid,)).fetchone()["nome"]
            # Notificar admins
            admins = db.execute("SELECT id FROM usuarios WHERE tipo='admin'").fetchall()
            for adm in admins:
                notificar(adm["id"], "conclusao",
                    f"Curso concluído: {aluno_nome}",
                    f"Aluno concluiu '{prova['curso_titulo'] if 'curso_titulo' in prova.keys() else 'curso'}' com nota {nota}",
                    f"/diploma/{prova['curso_id']}")
    db.close()
    return redirect(url_for("resultado_prova",pid=pid))

@app.route("/prova/<int:pid>/resultado")
@login_required
def resultado_prova(pid):
    db = get_db(); uid = session["user_id"]
    tipo = session.get("user_tipo","aluno")
    is_preview = tipo in ("admin","professor") or bool(request.args.get("preview"))
    prova     = db.execute("SELECT p.*,c.titulo AS curso_titulo FROM provas p JOIN cursos c ON p.curso_id=c.id WHERE p.id=?",(pid,)).fetchone()
    # Para preview: monta tentativa fake com a nota passada via query string
    if is_preview:
        nota_preview = float(request.args.get("nota", 0))
        tentativa = {"nota": nota_preview, "data": "—", "preview": True}
        db.close()
        return render_template("resultado_prova.html", prova=prova, tentativa=tentativa,
                               concluido=False, is_preview=True)
    tentativa = db.execute("SELECT * FROM tentativas_prova WHERE aluno_id=? AND prova_id=? ORDER BY data DESC LIMIT 1",(uid,pid)).fetchone()
    mat       = db.execute("SELECT concluido FROM matriculas WHERE aluno_id=? AND curso_id=?",(uid,prova["curso_id"])).fetchone()
    db.close()
    return render_template("resultado_prova.html", prova=prova, tentativa=tentativa,
                           concluido=bool(mat and mat["concluido"]), is_preview=False)

# ── DIPLOMA ──────────────────────────────────────────────────────────────────
@app.route("/diploma/<int:cid>")
@login_required
def diploma(cid):
    db = get_db(); uid = session["user_id"]
    mat = db.execute("SELECT * FROM matriculas WHERE aluno_id=? AND curso_id=? AND concluido=1",(uid,cid)).fetchone()
    if not mat:
        db.close(); flash("Você ainda não concluiu este curso.","error")
        return redirect(url_for("dashboard_aluno"))
    curso = db.execute("SELECT c.*,u.nome AS professor_nome FROM cursos c LEFT JOIN usuarios u ON c.professor_id=u.id WHERE c.id=?",(cid,)).fetchone()
    aluno = db.execute("SELECT * FROM usuarios WHERE id=?",(uid,)).fetchone()
    nota_row = db.execute("SELECT tp.nota FROM tentativas_prova tp JOIN provas p ON tp.prova_id=p.id WHERE tp.aluno_id=? AND p.curso_id=? ORDER BY tp.nota DESC LIMIT 1",(uid,cid)).fetchone()
    db.close()
    return render_template("diploma.html", curso=curso, aluno=aluno,
                           conclusao=mat["data_matricula"] or datetime.now().strftime("%Y-%m-%d"),
                           nota_final=nota_row["nota"] if nota_row else None)

# ── MENSAGENS ────────────────────────────────────────────────────────────────
@app.route("/mensagens")
@login_required
def mensagens():
    db = get_db(); uid = session["user_id"]
    recebidas = db.execute("SELECT mg.*,u.nome AS de_nome FROM mensagens mg JOIN usuarios u ON mg.de_id=u.id WHERE mg.para_id=? ORDER BY mg.enviada_em DESC",(uid,)).fetchall()
    db.execute("UPDATE mensagens SET lida=1 WHERE para_id=?",(uid,)); db.commit(); db.close()
    return render_template("mensagens.html", mensagens=recebidas)

# ── PROFESSOR ────────────────────────────────────────────────────────────────
@app.route("/professor/dashboard")
@login_required
@professor_required
def dashboard_professor():
    db = get_db(); pid = session["user_id"]
    cursos = db.execute("SELECT * FROM cursos WHERE professor_id=?",(pid,)).fetchall()
    total_alunos = db.execute("SELECT COUNT(DISTINCT m.aluno_id) FROM matriculas m JOIN cursos c ON m.curso_id=c.id WHERE c.professor_id=?",(pid,)).fetchone()[0]
    db.close()
    return render_template("dashboard_professor.html", cursos=cursos, total_alunos=total_alunos)

# ── PROFESSOR API ROUTES ──────────────────────────────────────────────────────

@app.route("/professor/api/alunos/<int:cid>")
@login_required
@professor_required
def prof_api_alunos(cid):
    db = get_db()
    alunos = db.execute(
        "SELECT u.id, u.nome FROM matriculas m JOIN usuarios u ON m.aluno_id=u.id WHERE m.curso_id=?",
        (cid,)
    ).fetchall()
    db.close()
    return jsonify({"ok": True, "alunos": [dict(a) for a in alunos]})

@app.route("/professor/api/presenca", methods=["POST"])
@login_required
@professor_required
def prof_api_presenca():
    data = request.get_json(force=True)
    curso_id  = data.get("curso_id")
    data_aula = data.get("data", "")
    registros = data.get("registros", [])
    if not curso_id or not data_aula:
        return jsonify({"ok": False, "erro": "Dados incompletos."}), 400
    db = get_db()
    for r in registros:
        db.execute(
            "INSERT OR REPLACE INTO presencas (aluno_id, curso_id, data, presente, lancado_por) VALUES (?,?,?,?,?)",
            (r["aluno_id"], curso_id, data_aula, r.get("presente", 0), session["user_id"])
        )
    db.commit(); db.close()
    return jsonify({"ok": True})

@app.route("/professor/api/todos-alunos")
@login_required
@professor_required
def prof_api_todos_alunos():
    pid = session["user_id"]
    curso_id = request.args.get("curso_id", "")
    db = get_db()
    if curso_id:
        rows = db.execute("""
            SELECT u.id, u.nome, u.email, c.titulo AS curso_titulo, m.concluido,
                (SELECT COUNT(*) FROM presencas WHERE aluno_id=u.id AND curso_id=:cid AND presente=1) AS presencas,
                (SELECT COUNT(DISTINCT data) FROM presencas WHERE aluno_id=u.id AND curso_id=:cid) AS total_dias,
                (SELECT tp.nota FROM tentativas_prova tp JOIN provas p ON tp.prova_id=p.id
                 WHERE tp.aluno_id=u.id AND p.curso_id=:cid ORDER BY tp.data DESC LIMIT 1) AS nota
            FROM matriculas m JOIN usuarios u ON m.aluno_id=u.id
            JOIN cursos c ON m.curso_id=c.id
            WHERE m.curso_id=:cid
        """, {"cid": int(curso_id)}).fetchall()
    else:
        rows = db.execute("""
            SELECT u.id, u.nome, u.email, c.titulo AS curso_titulo, m.concluido,
                (SELECT COUNT(*) FROM presencas WHERE aluno_id=u.id AND curso_id=c.id AND presente=1) AS presencas,
                (SELECT COUNT(DISTINCT data) FROM presencas WHERE aluno_id=u.id AND curso_id=c.id) AS total_dias,
                (SELECT tp.nota FROM tentativas_prova tp JOIN provas p ON tp.prova_id=p.id
                 WHERE tp.aluno_id=u.id AND p.curso_id=c.id ORDER BY tp.data DESC LIMIT 1) AS nota
            FROM matriculas m JOIN usuarios u ON m.aluno_id=u.id
            JOIN cursos c ON m.curso_id=c.id
            WHERE c.professor_id=?
            ORDER BY c.id, u.nome
        """, (pid,)).fetchall()
    db.close()
    return jsonify({"ok": True, "alunos": [dict(r) for r in rows]})

@app.route("/professor/api/inbox")
@login_required
@professor_required
def prof_api_inbox():
    uid = session["user_id"]
    db = get_db()
    msgs = db.execute("""
        SELECT mg.id, mg.assunto, mg.corpo, mg.lida, mg.enviada_em,
               u.nome AS de_nome
        FROM mensagens mg JOIN usuarios u ON mg.de_id=u.id
        WHERE mg.para_id=? ORDER BY mg.enviada_em DESC
    """, (uid,)).fetchall()
    db.execute("UPDATE mensagens SET lida=1 WHERE para_id=?", (uid,))
    db.commit(); db.close()
    return jsonify({"ok": True, "mensagens": [dict(m) for m in msgs]})

@app.route("/professor/api/mensagem", methods=["POST"])
@login_required
@professor_required
def prof_api_mensagem():
    pid = session["user_id"]
    data = request.get_json(force=True)
    para_id = data.get("para_id")
    assunto = data.get("assunto", "")
    corpo   = data.get("corpo", "").strip()
    if not para_id or not corpo:
        return jsonify({"ok": False, "erro": "Destinatário e corpo são obrigatórios."}), 400
    db = get_db()
    db.execute("INSERT INTO mensagens (de_id, para_id, assunto, corpo) VALUES (?,?,?,?)",
               (pid, para_id, assunto, corpo))
    db.commit()
    remetente = db.execute("SELECT nome FROM usuarios WHERE id=?", (pid,)).fetchone()["nome"]
    notificar(int(para_id), "mensagem",
        f"Nova mensagem de {remetente}",
        assunto or "(sem assunto)",
        "/mensagens")
    db.close()
    return jsonify({"ok": True})

@app.route("/professor/api/chamados", methods=["GET", "POST"])
@login_required
@professor_required
def prof_api_chamados():
    pid = session["user_id"]
    db = get_db()
    if request.method == "POST":
        data = request.get_json(force=True)
        assunto    = data.get("assunto", "").strip()
        descricao  = data.get("descricao", "").strip()
        prioridade = data.get("prioridade", "normal")
        if not assunto or not descricao:
            db.close(); return jsonify({"ok": False, "erro": "Assunto e descrição são obrigatórios."}), 400
        db.execute(
            "INSERT INTO chamados_suporte (professor_id, assunto, descricao, prioridade) VALUES (?,?,?,?)",
            (pid, assunto, descricao, prioridade)
        )
        db.commit()
        prof_nome = session.get("user_nome", "Professor")
        admins = db.execute("SELECT id FROM usuarios WHERE tipo='admin'").fetchall()
        for adm in admins:
            notificar(adm["id"], "chamado",
                f"Novo chamado: {assunto}",
                f"{prof_nome} abriu um chamado com prioridade {prioridade}.",
                "/admin")
        db.close()
        return jsonify({"ok": True})
    # GET
    rows = db.execute(
        "SELECT * FROM chamados_suporte WHERE professor_id=? ORDER BY criado_em DESC",
        (pid,)
    ).fetchall()
    db.close()
    return jsonify({"ok": True, "chamados": [dict(r) for r in rows]})

@app.route("/professor/api/provas/<int:cid>")
@login_required
@professor_required
def prof_api_provas(cid):
    db = get_db()
    provas = db.execute(
        "SELECT id, titulo, descricao, nota_minima, criado_em FROM provas WHERE curso_id=? ORDER BY criado_em DESC",
        (cid,)
    ).fetchall()
    db.close()
    return jsonify({"ok": True, "provas": [dict(p) for p in provas]})

@app.route("/solicitar-senha", methods=["GET", "POST"])
def solicitar_senha():
    erro = None
    ok = False
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        nova_senha = request.form.get("nova_senha", "")
        if not email or len(nova_senha) < 6:
            erro = "Preencha o e-mail e a nova senha (mínimo 6 caracteres)."
        else:
            db = get_db()
            aluno = db.execute(
                "SELECT id FROM usuarios WHERE lower(email)=? AND tipo='aluno'", (email,)
            ).fetchone()
            if not aluno:
                db.close()
                erro = "E-mail não encontrado ou não pertence a um aluno."
            else:
                db.execute(
                    "INSERT INTO solicitacoes_senha (aluno_id, nova_senha) VALUES (?,?)",
                    (aluno["id"], hash_senha(nova_senha))
                )
                db.commit()
                admins = db.execute("SELECT id FROM usuarios WHERE tipo='admin'").fetchall()
                for adm in admins:
                    notificar(adm["id"], "senha",
                        "Solicitação de nova senha",
                        f"Aluno '{email}' solicitou redefinição de senha.",
                        "/admin")
                db.close()
                ok = True
    return render_template("solicitar_senha.html", erro=erro, ok=ok)

@app.route("/admin/api/senha/<int:sid>", methods=["POST"])
@login_required
@admin_required
def admin_resolver_senha(sid):
    acao = request.get_json(force=True).get("acao", "")
    db = get_db()
    sol = db.execute("SELECT * FROM solicitacoes_senha WHERE id=?", (sid,)).fetchone()
    if not sol:
        db.close()
        return jsonify({"ok": False, "erro": "Solicitação não encontrada."}), 404
    if acao == "aprovar":
        db.execute("UPDATE usuarios SET senha=? WHERE id=?", (sol["nova_senha"], sol["aluno_id"]))
        db.execute("UPDATE solicitacoes_senha SET status='aprovado', resolvido_em=datetime('now') WHERE id=?", (sid,))
        notificar(sol["aluno_id"], "senha", "Senha atualizada!", "Sua nova senha foi aprovada pelo administrador.", "/login/aluno")
    elif acao == "rejeitar":
        db.execute("UPDATE solicitacoes_senha SET status='rejeitado', resolvido_em=datetime('now') WHERE id=?", (sid,))
        notificar(sol["aluno_id"], "senha", "Solicitação de senha rejeitada", "O administrador não aprovou a alteração. Entre em contato.", "/login/aluno")
    db.commit(); db.close()
    return jsonify({"ok": True})

@app.route("/professor/alunos/<int:cid>")
@login_required
@professor_required
def prof_alunos(cid):
    db = get_db()
    curso  = db.execute("SELECT * FROM cursos WHERE id=?",(cid,)).fetchone()
    alunos = db.execute("""
        SELECT u.id,u.nome,u.email,m.data_matricula,m.concluido,
            (SELECT COUNT(*) FROM presencas WHERE aluno_id=u.id AND curso_id=:cid AND presente=1) AS presencas,
            (SELECT COUNT(DISTINCT data) FROM presencas WHERE aluno_id=u.id AND curso_id=:cid) AS total_dias,
            (SELECT tp.nota FROM tentativas_prova tp JOIN provas p ON tp.prova_id=p.id
             WHERE tp.aluno_id=u.id AND p.curso_id=:cid ORDER BY tp.data DESC LIMIT 1) AS nota
        FROM matriculas m JOIN usuarios u ON m.aluno_id=u.id WHERE m.curso_id=:cid
    """,{"cid":cid}).fetchall()
    db.close()
    return render_template("prof_alunos.html", curso=curso, alunos=alunos)

@app.route("/professor/presenca/<int:cid>", methods=["GET","POST"])
@login_required
@professor_required
def prof_presenca(cid):
    db = get_db()
    curso  = db.execute("SELECT * FROM cursos WHERE id=?",(cid,)).fetchone()
    alunos = db.execute("SELECT u.id,u.nome FROM matriculas m JOIN usuarios u ON m.aluno_id=u.id WHERE m.curso_id=?",(cid,)).fetchall()
    if request.method == "POST":
        data_aula = request.form.get("data","")
        if data_aula:
            for a in alunos:
                presente = 1 if request.form.get(f"p{a['id']}") else 0
                db.execute("INSERT OR REPLACE INTO presencas (aluno_id,curso_id,data,presente,lancado_por) VALUES (?,?,?,?,?)",
                           (a["id"],cid,data_aula,presente,session["user_id"]))
            db.commit(); flash("Presença salva!","success")
    historico = db.execute("SELECT p.data,u.nome,p.presente FROM presencas p JOIN usuarios u ON p.aluno_id=u.id WHERE p.curso_id=? ORDER BY p.data DESC,u.nome",(cid,)).fetchall()
    db.close()
    return render_template("prof_presenca.html", curso=curso, alunos=alunos, historico=historico)

@app.route("/professor/mensagem", methods=["GET","POST"])
@login_required
@professor_required
def prof_mensagem():
    db = get_db(); pid = session["user_id"]
    alunos = db.execute("SELECT DISTINCT u.id,u.nome FROM usuarios u JOIN matriculas m ON u.id=m.aluno_id JOIN cursos c ON m.curso_id=c.id WHERE c.professor_id=?",(pid,)).fetchall()
    if request.method == "POST":
        para_id = request.form.get("para_id","")
        assunto = request.form.get("assunto","")
        corpo   = request.form.get("corpo","").strip()
        if para_id and corpo:
            db.execute("INSERT INTO mensagens (de_id,para_id,assunto,corpo) VALUES (?,?,?,?)",(pid,para_id,assunto,corpo))
            db.commit(); flash("Mensagem enviada!","success")
    db.close()
    return render_template("prof_mensagem.html", alunos=alunos)

@app.route("/professor/provas/<int:cid>", methods=["GET","POST"])
@login_required
@professor_required
def prof_provas(cid):
    db = get_db()
    curso = db.execute("SELECT * FROM cursos WHERE id=?",(cid,)).fetchone()
    if request.method == "POST":
        titulo    = request.form.get("titulo","").strip()
        descricao = request.form.get("descricao","").strip()
        if titulo:
            db.execute("INSERT INTO provas (curso_id,titulo,descricao) VALUES (?,?,?)",(cid,titulo,descricao))
            prova_id  = db.execute("SELECT last_insert_rowid()").fetchone()[0]
            enunciados = request.form.getlist("enunciado[]")
            alt_a,alt_b,alt_c,alt_d,corretas = (request.form.getlist(k) for k in ("alt_a[]","alt_b[]","alt_c[]","alt_d[]","correta[]"))
            for i,e in enumerate(enunciados):
                if e.strip():
                    db.execute("INSERT INTO questoes (prova_id,enunciado,alternativa_a,alternativa_b,alternativa_c,alternativa_d,resposta_correta) VALUES (?,?,?,?,?,?,?)",
                               (prova_id,e,alt_a[i] if i<len(alt_a) else "",alt_b[i] if i<len(alt_b) else "",
                                alt_c[i] if i<len(alt_c) else "",alt_d[i] if i<len(alt_d) else "",
                                corretas[i] if i<len(corretas) else "a"))
            db.commit(); flash("Prova criada!","success")
    provas = db.execute("SELECT * FROM provas WHERE curso_id=? ORDER BY criado_em DESC",(cid,)).fetchall()
    db.close()
    return render_template("prof_provas.html", curso=curso, provas=provas)


# ── PAGAMENTOS ───────────────────────────────────────────────────────────────
COMPROVANTES_DIR = os.path.join(BASE_DIR, "static", "comprovantes")
os.makedirs(COMPROVANTES_DIR, exist_ok=True)
ALLOWED_COMPROVANTE_EXT = {"png","jpg","jpeg","webp","pdf"}

@app.route("/curso/<int:cid>/pagar")
@login_required
def pagamento_curso(cid):
    if session.get("user_tipo") != "aluno":
        return redirect(url_for("curso_detalhe", cid=cid))
    db = get_db()
    curso = db.execute("SELECT * FROM cursos WHERE id=? AND pago=1",(cid,)).fetchone()
    if not curso:
        db.close(); return redirect(url_for("curso_detalhe", cid=cid))
    # Already matriculado
    if db.execute("SELECT 1 FROM matriculas WHERE aluno_id=? AND curso_id=?",(session["user_id"],cid)).fetchone():
        db.close(); return redirect(url_for("aula_index", cid=cid))
    pagamento = db.execute("SELECT * FROM pagamentos WHERE aluno_id=? AND curso_id=?",(session["user_id"],cid)).fetchone()
    db.close()
    return render_template("pagamento.html", curso=curso, pagamento=pagamento)

@app.route("/curso/<int:cid>/pagar", methods=["POST"])
@login_required
def enviar_comprovante(cid):
    if session.get("user_tipo") != "aluno":
        return redirect(url_for("curso_detalhe", cid=cid))
    uid = session["user_id"]
    db = get_db()
    curso = db.execute("SELECT * FROM cursos WHERE id=? AND pago=1",(cid,)).fetchone()
    if not curso:
        db.close(); return redirect(url_for("curso_detalhe", cid=cid))
    comp_file = ""
    f = request.files.get("comprovante")
    if f and f.filename:
        ext = f.filename.rsplit(".",1)[1].lower() if "." in f.filename else ""
        if ext in ALLOWED_COMPROVANTE_EXT:
            fname = f"comp_{uid}_{cid}_{int(datetime.now().timestamp())}.{ext}"
            f.save(os.path.join(COMPROVANTES_DIR, fname))
            comp_file = fname
    obs = (request.form.get("observacao") or "").strip()
    # Upsert
    existing = db.execute("SELECT id FROM pagamentos WHERE aluno_id=? AND curso_id=?",(uid,cid)).fetchone()
    if existing:
        db.execute("UPDATE pagamentos SET status='pendente', comprovante=?, observacao=?, solicitado_em=datetime('now') WHERE aluno_id=? AND curso_id=?",
                   (comp_file or existing["comprovante"] if not comp_file else comp_file, obs, uid, cid))
    else:
        db.execute("INSERT INTO pagamentos (aluno_id,curso_id,status,comprovante,observacao) VALUES (?,?,?,?,?)",
                   (uid, cid, "pendente", comp_file, obs))
    db.commit()
    # Notify admins
    aluno_nome = session.get("user_nome","Aluno")
    admins = db.execute("SELECT id FROM usuarios WHERE tipo='admin'").fetchall()
    for adm in admins:
        notificar(adm["id"], "pagamento", f"Comprovante recebido: {aluno_nome}",
                  f"Aluno enviou comprovante para '{curso['titulo']}'.",
                  f"/admin#pagamentos")
    db.close()
    return redirect(url_for("pagamento_curso", cid=cid))

@app.route("/comprovantes/<path:filename>")
@login_required
def serve_comprovante(filename):
    # Only admin can view
    if session.get("user_tipo") != "admin":
        return "Acesso negado", 403
    from flask import send_from_directory
    return send_from_directory(COMPROVANTES_DIR, filename)

# ── ADMIN: PAGAMENTOS ─────────────────────────────────────────────────────────
@app.route("/admin/api/pagamentos")
@login_required
@admin_required
def admin_listar_pagamentos():
    db = get_db()
    rows = db.execute("""
        SELECT p.*, u.nome AS aluno_nome, u.email AS aluno_email,
               c.titulo AS curso_titulo, c.preco
        FROM pagamentos p
        JOIN usuarios u ON p.aluno_id=u.id
        JOIN cursos c ON p.curso_id=c.id
        ORDER BY p.solicitado_em DESC
    """).fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])

@app.route("/admin/api/pagamentos/<int:pid>/aprovar", methods=["POST"])
@login_required
@admin_required
def admin_aprovar_pagamento(pid):
    db = get_db()
    pag = db.execute("SELECT * FROM pagamentos WHERE id=?",(pid,)).fetchone()
    if not pag:
        db.close(); return jsonify({"ok":False,"erro":"Não encontrado"}), 404
    db.execute("UPDATE pagamentos SET status='aprovado', aprovado_em=datetime('now') WHERE id=?",(pid,))
    db.execute("INSERT OR IGNORE INTO matriculas (aluno_id,curso_id) VALUES (?,?)",
               (pag["aluno_id"], pag["curso_id"]))
    db.commit()
    notificar(pag["aluno_id"], "pagamento",
              "Pagamento aprovado! ✅",
              "Seu pagamento foi aprovado. Você já pode acessar o curso.",
              f"/curso/{pag['curso_id']}/aulas")
    db.close()
    return jsonify({"ok": True})

@app.route("/admin/api/pagamentos/<int:pid>/rejeitar", methods=["POST"])
@login_required
@admin_required
def admin_rejeitar_pagamento(pid):
    db = get_db()
    pag = db.execute("SELECT * FROM pagamentos WHERE id=?",(pid,)).fetchone()
    if not pag:
        db.close(); return jsonify({"ok":False,"erro":"Não encontrado"}), 404
    motivo = (request.json or {}).get("motivo","")
    db.execute("UPDATE pagamentos SET status='rejeitado' WHERE id=?",(pid,))
    db.commit()
    notificar(pag["aluno_id"], "pagamento",
              "Comprovante rejeitado ❌",
              f"Seu comprovante não foi aceito. {motivo}".strip(),
              f"/curso/{pag['curso_id']}/pagar")
    db.close()
    return jsonify({"ok": True})

# ── ADMIN ────────────────────────────────────────────────────────────────────
@app.route("/admin")
@login_required
@admin_required
def admin_dashboard():
    db = get_db()
    cursos = [dict(r) for r in db.execute("""
        SELECT c.*,u.nome AS professor_nome,
            (SELECT COUNT(*) FROM matriculas WHERE curso_id=c.id) AS total_alunos,
            (SELECT COUNT(*) FROM aulas a JOIN modulos m ON a.modulo_id=m.id WHERE m.curso_id=c.id) AS total_aulas
        FROM cursos c LEFT JOIN usuarios u ON c.professor_id=u.id ORDER BY c.id DESC
    """).fetchall()]
    colabs = [dict(r) for r in db.execute("SELECT * FROM usuarios WHERE tipo IN ('professor','admin') ORDER BY criado_em DESC").fetchall()]
    alunos = [dict(r) for r in db.execute("SELECT u.*,(SELECT COUNT(*) FROM matriculas WHERE aluno_id=u.id) AS total_cursos FROM usuarios u WHERE u.tipo='aluno' ORDER BY u.criado_em DESC").fetchall()]
    db.close()
    return render_template("admin.html", cursos=cursos, colabs=colabs, alunos=alunos)

@app.route("/admin/api/cursos", methods=["POST"])
@login_required
@admin_required
def admin_criar_curso():
    # Always use form fields (FormData from JS)
    titulo    = (request.form.get("titulo") or "").strip()
    descricao = (request.form.get("descricao") or "").strip()
    tag       = (request.form.get("tag") or "Geral").strip()
    icone     = (request.form.get("icone") or "📚").strip()
    nivel     = request.form.get("nivel") or "Iniciante"
    professor = (request.form.get("professor") or "").strip()
    try:
        horas = int(request.form.get("horas") or 0)
    except ValueError:
        horas = 0

    if not titulo or not descricao:
        return jsonify({"ok": False, "erro": "Título e descrição são obrigatórios."}), 400

    cover_img = ""
    f = request.files.get("cover")
    if f and f.filename and allowed_file(f.filename):
        ext = f.filename.rsplit(".", 1)[1].lower()
        fname = secure_filename(f"tmp_{int(datetime.now().timestamp())}.{ext}")
        f.save(os.path.join(COVERS_DIR, fname))
        cover_img = fname

    video_filename = ""
    vf = request.files.get("video")
    if vf and vf.filename and allowed_video_file(vf.filename):
        ext = vf.filename.rsplit(".", 1)[1].lower()
        vname = secure_filename(f"tmp_video_{int(datetime.now().timestamp())}.{ext}")
        vf.save(os.path.join(VIDEOS_DIR, vname))
        video_filename = vname

    pago = 1 if request.form.get("pago") == "1" else 0
    try:
        preco = float(request.form.get("preco") or 0)
    except ValueError:
        preco = 0.0
    chave_pix = (request.form.get("chave_pix") or "").strip()

    db = get_db()
    prof = db.execute("SELECT id FROM usuarios WHERE nome=? AND tipo IN ('professor','admin')", (professor,)).fetchone()
    db.execute("INSERT INTO cursos (titulo,descricao,tag,icone,cover_img,video_filename,nivel,horas,professor_id,pago,preco,chave_pix) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
               (titulo, descricao, tag, icone, cover_img, video_filename, nivel, horas, prof["id"] if prof else None, pago, preco, chave_pix))
    db.commit()
    cid = db.execute("SELECT last_insert_rowid()").fetchone()[0]

    if cover_img and cover_img.startswith("tmp_"):
        ext = cover_img.rsplit(".", 1)[1]
        final_name = f"curso_{cid}.{ext}"
        os.rename(os.path.join(COVERS_DIR, cover_img), os.path.join(COVERS_DIR, final_name))
        db.execute("UPDATE cursos SET cover_img=? WHERE id=?", (final_name, cid))
        db.commit()

    if video_filename and video_filename.startswith("tmp_video_"):
        ext = video_filename.rsplit(".", 1)[1]
        final_vname = f"curso_video_{cid}.{ext}"
        os.rename(os.path.join(VIDEOS_DIR, video_filename), os.path.join(VIDEOS_DIR, final_vname))
        db.execute("UPDATE cursos SET video_filename=? WHERE id=?", (final_vname, cid))
        db.commit()

    db.close()
    return jsonify({"ok": True, "id": cid})

@app.route("/admin/api/cursos/<int:cid>", methods=["PUT"])
@login_required
@admin_required
def admin_editar_curso(cid):
    titulo    = (request.form.get("titulo") or "").strip()
    descricao = (request.form.get("descricao") or "").strip()
    tag       = (request.form.get("tag") or "Geral").strip()
    icone     = (request.form.get("icone") or "📚").strip()
    nivel     = request.form.get("nivel") or "Iniciante"
    professor = (request.form.get("professor") or "").strip()
    try:
        horas = int(request.form.get("horas") or 0)
    except ValueError:
        horas = 0

    if not titulo or not descricao:
        return jsonify({"ok": False, "erro": "Título e descrição são obrigatórios."}), 400

    db = get_db()
    current = db.execute("SELECT cover_img, video_filename FROM cursos WHERE id=?", (cid,)).fetchone()
    cover_img = (current["cover_img"] or "") if current else ""
    video_filename = (current["video_filename"] or "") if current else ""

    f = request.files.get("cover")
    if f and f.filename and allowed_file(f.filename):
        if cover_img:
            old_path = os.path.join(COVERS_DIR, cover_img)
            if os.path.exists(old_path):
                os.remove(old_path)
        ext = f.filename.rsplit(".", 1)[1].lower()
        fname = f"curso_{cid}.{ext}"
        f.save(os.path.join(COVERS_DIR, fname))
        cover_img = fname

    # Handle video: new upload, explicit removal, or keep existing
    if request.form.get("video_remove") == "1":
        if video_filename:
            old_vpath = os.path.join(VIDEOS_DIR, video_filename)
            if os.path.exists(old_vpath):
                os.remove(old_vpath)
        video_filename = ""
    else:
        vf = request.files.get("video")
        if vf and vf.filename and allowed_video_file(vf.filename):
            if video_filename:
                old_vpath = os.path.join(VIDEOS_DIR, video_filename)
                if os.path.exists(old_vpath):
                    os.remove(old_vpath)
            ext = vf.filename.rsplit(".", 1)[1].lower()
            vname = f"curso_video_{cid}.{ext}"
            vf.save(os.path.join(VIDEOS_DIR, vname))
            video_filename = vname

    pago = 1 if request.form.get("pago") == "1" else 0
    try:
        preco = float(request.form.get("preco") or 0)
    except ValueError:
        preco = 0.0
    chave_pix = (request.form.get("chave_pix") or "").strip()

    prof = db.execute("SELECT id FROM usuarios WHERE nome=? AND tipo IN ('professor','admin')", (professor,)).fetchone()
    db.execute("UPDATE cursos SET titulo=?,descricao=?,tag=?,icone=?,cover_img=?,video_filename=?,nivel=?,horas=?,professor_id=?,pago=?,preco=?,chave_pix=? WHERE id=?",
               (titulo, descricao, tag, icone, cover_img, video_filename, nivel, horas, prof["id"] if prof else None, pago, preco, chave_pix, cid))
    db.commit(); db.close()
    return jsonify({"ok": True})

@app.route("/admin/api/cursos/<int:cid>", methods=["DELETE"])
@login_required
@admin_required
def admin_deletar_curso(cid):
    db = get_db()
    row = db.execute("SELECT cover_img, video_filename FROM cursos WHERE id=?", (cid,)).fetchone()
    if row and row["cover_img"]:
        old_path = os.path.join(COVERS_DIR, row["cover_img"])
        if os.path.exists(old_path):
            os.remove(old_path)
    if row and row["video_filename"]:
        old_vpath = os.path.join(VIDEOS_DIR, row["video_filename"])
        if os.path.exists(old_vpath):
            os.remove(old_vpath)
    db.execute("DELETE FROM cursos WHERE id=?", (cid,)); db.commit(); db.close()
    return jsonify({"ok": True})

@app.route("/covers/<path:filename>")
def serve_cover(filename):
    from flask import send_from_directory
    return send_from_directory(COVERS_DIR, filename)

@app.route("/videos/<path:filename>")
def serve_video(filename):
    from flask import send_from_directory
    return send_from_directory(VIDEOS_DIR, filename)

@app.route("/admin/api/colabs", methods=["POST"])
@login_required
@admin_required
def admin_criar_colab():
    data = request.get_json(force=True)
    senha_raw = data.get("senha", "").strip()
    if not senha_raw:
        return jsonify({"ok": False, "erro": "Informe uma senha para o colaborador."}), 400
    senha = hash_senha(senha_raw)
    db = get_db()
    try:
        db.execute("INSERT INTO usuarios (nome,email,senha,tipo) VALUES (?,?,?,?)",
                   (data["nome"], data["email"], senha, data.get("funcao", "professor").lower()))
        db.commit(); uid = db.execute("SELECT last_insert_rowid()").fetchone()[0]; db.close()
        return jsonify({"ok": True, "id": uid})
    except Exception:
        db.close(); return jsonify({"ok": False, "erro": "E-mail já cadastrado."}), 400

@app.route("/admin/api/colabs/<int:uid>", methods=["PUT"])
@login_required
@admin_required
def admin_editar_colab(uid):
    data = request.get_json(force=True); db = get_db()
    senha_raw = data.get("senha", "").strip()
    if senha_raw:
        db.execute("UPDATE usuarios SET nome=?,email=?,tipo=?,senha=? WHERE id=?",
                   (data["nome"], data["email"], data.get("funcao","professor").lower(), hash_senha(senha_raw), uid))
    else:
        db.execute("UPDATE usuarios SET nome=?,email=?,tipo=? WHERE id=?",
                   (data["nome"], data["email"], data.get("funcao","professor").lower(), uid))
    db.commit(); db.close(); return jsonify({"ok": True})

@app.route("/admin/api/colabs/<int:uid>", methods=["DELETE"])
@login_required
@admin_required
def admin_deletar_colab(uid):
    if uid == session.get("user_id"): return jsonify({"ok":False,"erro":"Não pode remover a si mesmo."}),400
    db = get_db(); db.execute("DELETE FROM usuarios WHERE id=? AND tipo!='aluno'",(uid,)); db.commit(); db.close()
    return jsonify({"ok":True})

@app.route("/admin/api/alunos/<int:uid>", methods=["DELETE"])
@login_required
@admin_required
def admin_deletar_aluno(uid):
    db = get_db(); db.execute("DELETE FROM usuarios WHERE id=? AND tipo='aluno'",(uid,)); db.commit(); db.close()
    return jsonify({"ok":True})

# ── TROCA DE SENHA ────────────────────────────────────────────────────────────
@app.route("/aluno/solicitar-senha", methods=["POST"])
@login_required
def solicitar_troca_senha():
    uid = session["user_id"]
    nova_senha = request.get_json(force=True).get("nova_senha", "").strip()
    if len(nova_senha) < 6:
        return jsonify({"ok": False, "erro": "Senha mínima de 6 caracteres."}), 400
    db = get_db()
    # Cancela solicitações pendentes anteriores
    db.execute("UPDATE solicitacoes_senha SET status='cancelada' WHERE aluno_id=? AND status='pendente'", (uid,))
    db.execute("INSERT INTO solicitacoes_senha (aluno_id, nova_senha) VALUES (?,?)",
               (uid, hash_senha(nova_senha)))
    db.commit()
    aluno_nome = db.execute("SELECT nome FROM usuarios WHERE id=?", (uid,)).fetchone()["nome"]
    admins = db.execute("SELECT id FROM usuarios WHERE tipo='admin'").fetchall()
    for adm in admins:
        notificar(adm["id"], "senha",
            f"Troca de senha: {aluno_nome}",
            "Aluno solicitou redefinição de senha.",
            "/admin")
    db.close()
    return jsonify({"ok": True})

@app.route("/admin/api/solicitacoes-senha")
@login_required
@admin_required
def admin_listar_solicitacoes_senha():
    db = get_db()
    rows = db.execute("""
        SELECT s.id, s.status, s.solicitado_em, u.nome, u.email
        FROM solicitacoes_senha s JOIN usuarios u ON s.aluno_id=u.id
        WHERE s.status='pendente' ORDER BY s.solicitado_em DESC
    """).fetchall()
    db.close()
    return jsonify({"ok": True, "solicitacoes": [dict(r) for r in rows]})

@app.route("/admin/api/solicitacoes-senha/<int:sid>/aprovar", methods=["POST"])
@login_required
@admin_required
def admin_aprovar_senha(sid):
    db = get_db()
    sol = db.execute("SELECT * FROM solicitacoes_senha WHERE id=? AND status='pendente'", (sid,)).fetchone()
    if not sol:
        db.close(); return jsonify({"ok": False, "erro": "Solicitação não encontrada."}), 404
    db.execute("UPDATE usuarios SET senha=? WHERE id=?", (sol["nova_senha"], sol["aluno_id"]))
    db.execute("UPDATE solicitacoes_senha SET status='aprovada', resolvido_em=datetime('now') WHERE id=?", (sid,))
    db.commit()
    notificar(sol["aluno_id"], "senha", "Senha atualizada!",
        "Sua solicitação de troca de senha foi aprovada.", "/aluno/dashboard")
    db.close()
    return jsonify({"ok": True})

@app.route("/admin/api/solicitacoes-senha/<int:sid>/rejeitar", methods=["POST"])
@login_required
@admin_required
def admin_rejeitar_senha(sid):
    db = get_db()
    db.execute("UPDATE solicitacoes_senha SET status='rejeitada', resolvido_em=datetime('now') WHERE id=?", (sid,))
    db.commit(); db.close()
    return jsonify({"ok": True})

@app.route("/admin/api/modulos", methods=["POST"])
@login_required
@admin_required
def admin_criar_modulo():
    data = request.get_json(force=True); db = get_db()
    db.execute("INSERT INTO modulos (curso_id,titulo,ordem) VALUES (?,?,?)",(data["curso_id"],data["titulo"],data.get("ordem",0)))
    db.commit(); mid = db.execute("SELECT last_insert_rowid()").fetchone()[0]; db.close()
    return jsonify({"ok":True,"id":mid})

@app.route("/admin/api/modulos/<int:mid>", methods=["PUT"])
@login_required
@admin_required
def admin_editar_modulo(mid):
    data = request.get_json(force=True); db = get_db()
    db.execute("UPDATE modulos SET titulo=?,ordem=? WHERE id=?",(data["titulo"],data.get("ordem",0),mid))
    db.commit(); db.close(); return jsonify({"ok":True})

@app.route("/admin/api/modulos/<int:mid>", methods=["DELETE"])
@login_required
@admin_required
def admin_deletar_modulo(mid):
    db = get_db(); db.execute("DELETE FROM modulos WHERE id=?",(mid,)); db.commit(); db.close()
    return jsonify({"ok":True})

@app.route("/admin/api/aulas", methods=["POST"])
@login_required
@admin_required
def admin_criar_aula():
    data = request.get_json(force=True); db = get_db()
    db.execute("INSERT INTO aulas (modulo_id,titulo,conteudo_html,video_url,duracao_min,ordem) VALUES (?,?,?,?,?,?)",
               (data["modulo_id"],data["titulo"],data.get("conteudo_html",""),data.get("video_url",""),int(data.get("duracao_min",10)),data.get("ordem",0)))
    db.commit(); aid = db.execute("SELECT last_insert_rowid()").fetchone()[0]; db.close()
    return jsonify({"ok":True,"id":aid})

@app.route("/admin/api/aulas/<int:aid>", methods=["PUT"])
@login_required
@admin_required
def admin_editar_aula(aid):
    data = request.get_json(force=True); db = get_db()
    db.execute("UPDATE aulas SET titulo=?,conteudo_html=?,video_url=?,duracao_min=?,ordem=? WHERE id=?",
               (data["titulo"],data.get("conteudo_html",""),data.get("video_url",""),int(data.get("duracao_min",10)),data.get("ordem",0),aid))
    db.commit(); db.close(); return jsonify({"ok":True})

@app.route("/admin/api/aulas/<int:aid>", methods=["DELETE"])
@login_required
@admin_required
def admin_deletar_aula(aid):
    db = get_db(); db.execute("DELETE FROM aulas WHERE id=?",(aid,)); db.commit(); db.close()
    return jsonify({"ok":True})

@app.route("/admin/api/cursos/<int:cid>/estrutura")
@login_required
@admin_required
def admin_estrutura_curso(cid):
    db = get_db()
    curso = dict(db.execute("SELECT * FROM cursos WHERE id=?",(cid,)).fetchone() or {})
    mods  = [dict(r) for r in db.execute("SELECT * FROM modulos WHERE curso_id=? ORDER BY ordem",(cid,)).fetchall()]
    for m in mods:
        m["aulas"] = [dict(r) for r in db.execute("SELECT * FROM aulas WHERE modulo_id=? ORDER BY ordem",(m["id"],)).fetchall()]
    provas = [dict(r) for r in db.execute("SELECT * FROM provas WHERE curso_id=?",(cid,)).fetchall()]
    for p in provas:
        p["questoes"] = [dict(r) for r in db.execute("SELECT * FROM questoes WHERE prova_id=?",(p["id"],)).fetchall()]
    db.close()
    return jsonify({"ok":True,"curso":curso,"modulos":mods,"provas":provas})

@app.route("/api/cursos")
def api_cursos():
    db = get_db()
    cursos = [dict(r) for r in db.execute("SELECT * FROM cursos WHERE ativo=1").fetchall()]
    db.close(); return jsonify(cursos)


# ── ADMIN: CHAMADOS DE SUPORTE ────────────────────────────────────────────────
@app.route("/admin/api/chamados")
@login_required
@admin_required
def admin_listar_chamados():
    db = get_db()
    rows = db.execute("""
        SELECT c.*, u.nome AS professor_nome
        FROM chamados_suporte c JOIN usuarios u ON c.professor_id=u.id
        ORDER BY c.criado_em DESC
    """).fetchall()
    db.close()
    return jsonify({"ok": True, "chamados": [dict(r) for r in rows]})

@app.route("/admin/api/chamados/<int:cid>/resolver", methods=["POST"])
@login_required
@admin_required
def admin_resolver_chamado(cid):
    data = request.get_json(force=True)
    resposta = data.get("resposta", "").strip()
    db = get_db()
    chamado = db.execute("SELECT * FROM chamados_suporte WHERE id=?", (cid,)).fetchone()
    db.execute(
        "UPDATE chamados_suporte SET status='resolvido', resposta=?, resolvido_em=datetime('now') WHERE id=?",
        (resposta, cid)
    )
    db.commit()
    if chamado:
        notificar(chamado["professor_id"], "chamado",
            "Chamado resolvido!",
            resposta or "Seu chamado foi marcado como resolvido.",
            "/professor/dashboard")
    db.close()
    return jsonify({"ok": True})


# ── NOTIFICAÇÕES API ─────────────────────────────────────────────────────────
@app.route("/api/notificacoes")
@login_required
def api_notificacoes():
    uid = session["user_id"]
    db = get_db()
    rows = db.execute(
        "SELECT * FROM notificacoes WHERE usuario_id=? ORDER BY criado_em DESC LIMIT 30",
        (uid,)
    ).fetchall()
    nao_lidas = db.execute(
        "SELECT COUNT(*) FROM notificacoes WHERE usuario_id=? AND lida=0", (uid,)
    ).fetchone()[0]
    db.close()
    return jsonify({"ok": True, "notificacoes": [dict(r) for r in rows], "nao_lidas": nao_lidas})

@app.route("/api/notificacoes/marcar-lidas", methods=["POST"])
@login_required
def api_marcar_notificacoes_lidas():
    uid = session["user_id"]
    data = request.get_json(force=True) or {}
    nid = data.get("id")
    db = get_db()
    if nid:
        db.execute("UPDATE notificacoes SET lida=1 WHERE id=? AND usuario_id=?", (nid, uid))
    else:
        db.execute("UPDATE notificacoes SET lida=1 WHERE usuario_id=?", (uid,))
    db.commit(); db.close()
    return jsonify({"ok": True})

@app.route("/api/notificacoes/count")
@login_required
def api_notificacoes_count():
    uid = session["user_id"]
    db = get_db()
    n = db.execute("SELECT COUNT(*) FROM notificacoes WHERE usuario_id=? AND lida=0", (uid,)).fetchone()[0]
    db.close()
    return jsonify({"ok": True, "count": n})

# ── PERFIL ───────────────────────────────────────────────────────────────────
@app.route("/perfil", methods=["GET", "POST"])
@login_required
def perfil():
    uid = session["user_id"]
    db = get_db()
    if request.method == "POST":
        nome     = request.form.get("nome", "").strip()
        bio      = request.form.get("bio", "").strip()
        telefone = request.form.get("telefone", "").strip()
        if nome:
            db.execute("UPDATE usuarios SET nome=?, bio=?, telefone=? WHERE id=?",
                       (nome, bio, telefone, uid))
            session["user_nome"] = nome
            # Foto
            f = request.files.get("foto")
            if f and f.filename and allowed_file(f.filename):
                ext = f.filename.rsplit(".", 1)[1].lower()
                fname = f"avatar_{uid}.{ext}"
                f.save(os.path.join(COVERS_DIR, fname))
                db.execute("UPDATE usuarios SET foto=? WHERE id=?", (fname, uid))
            db.commit()
            flash("Perfil atualizado!", "success")
        db.close()
        return redirect(url_for("perfil"))
    u = db.execute("SELECT * FROM usuarios WHERE id=?", (uid,)).fetchone()
    db.close()
    return render_template("perfil.html", u=u)

# ── ALUNO: ENVIAR MENSAGEM PARA PROFESSOR ────────────────────────────────────
@app.route("/aluno/mensagem", methods=["POST"])
@login_required
def aluno_enviar_mensagem():
    uid = session["user_id"]
    data = request.get_json(force=True)
    para_id = data.get("para_id")
    assunto = data.get("assunto", "").strip()
    corpo   = data.get("corpo", "").strip()
    if not para_id or not corpo:
        return jsonify({"ok": False, "erro": "Destinatário e corpo são obrigatórios."}), 400
    db = get_db()
    db.execute("INSERT INTO mensagens (de_id, para_id, assunto, corpo) VALUES (?,?,?,?)",
               (uid, para_id, assunto, corpo))
    db.commit()
    remetente = db.execute("SELECT nome FROM usuarios WHERE id=?", (uid,)).fetchone()["nome"]
    notificar(int(para_id), "mensagem",
        f"Nova mensagem de {remetente}",
        assunto or "(sem assunto)",
        "/professor/dashboard")
    db.close()
    return jsonify({"ok": True})

@app.route("/aluno/professores")
@login_required
def aluno_listar_professores():
    uid = session["user_id"]
    db = get_db()
    profs = db.execute("""
        SELECT DISTINCT u.id, u.nome FROM usuarios u
        JOIN cursos c ON c.professor_id=u.id
        JOIN matriculas m ON m.curso_id=c.id
        WHERE m.aluno_id=? AND u.tipo IN ('professor','admin')
    """, (uid,)).fetchall()
    db.close()
    return jsonify({"ok": True, "professores": [dict(p) for p in profs]})

# ── ALUNO: CHAMADO DE SUPORTE ─────────────────────────────────────────────────
@app.route("/aluno/chamados", methods=["GET", "POST"])
@login_required
def aluno_chamados():
    uid = session["user_id"]
    db = get_db()
    if request.method == "POST":
        data      = request.get_json(force=True)
        assunto   = data.get("assunto", "").strip()
        descricao = data.get("descricao", "").strip()
        prioridade = data.get("prioridade", "normal")
        if not assunto or not descricao:
            db.close()
            return jsonify({"ok": False, "erro": "Preencha assunto e descrição."}), 400
        db.execute(
            "INSERT INTO chamados_suporte (professor_id, assunto, descricao, prioridade) VALUES (?,?,?,?)",
            (uid, assunto, descricao, prioridade)
        )
        db.commit()
        admins = db.execute("SELECT id FROM usuarios WHERE tipo='admin'").fetchall()
        for adm in admins:
            notificar(adm["id"], "chamado",
                f"Chamado do aluno: {assunto}",
                f"{session.get('user_nome','Aluno')} abriu chamado com prioridade {prioridade}.",
                "/admin")
        db.close()
        return jsonify({"ok": True})
    rows = db.execute(
        "SELECT * FROM chamados_suporte WHERE professor_id=? ORDER BY criado_em DESC", (uid,)
    ).fetchall()
    db.close()
    return jsonify({"ok": True, "chamados": [dict(r) for r in rows]})

# ── ALUNO: FREQUÊNCIA PRÓPRIA ─────────────────────────────────────────────────
@app.route("/aluno/frequencia")
@login_required
def aluno_frequencia():
    uid = session["user_id"]
    db = get_db()
    rows = db.execute("""
        SELECT c.titulo, c.icone,
            COUNT(DISTINCT p.data) AS total_dias,
            SUM(p.presente) AS presencas,
            ROUND(SUM(p.presente)*100.0/NULLIF(COUNT(DISTINCT p.data),0),1) AS pct
        FROM matriculas m
        JOIN cursos c ON m.curso_id=c.id
        LEFT JOIN presencas p ON p.aluno_id=m.aluno_id AND p.curso_id=m.curso_id
        WHERE m.aluno_id=?
        GROUP BY c.id
    """, (uid,)).fetchall()
    db.close()
    return jsonify({"ok": True, "frequencia": [dict(r) for r in rows]})

# ── ALUNO: HISTÓRICO DE PROVAS ────────────────────────────────────────────────
@app.route("/aluno/historico-provas")
@login_required
def aluno_historico_provas():
    uid = session["user_id"]
    db = get_db()
    rows = db.execute("""
        SELECT tp.nota, tp.data, p.titulo AS prova_titulo, p.nota_minima,
               c.titulo AS curso_titulo
        FROM tentativas_prova tp
        JOIN provas p ON tp.prova_id=p.id
        JOIN cursos c ON p.curso_id=c.id
        WHERE tp.aluno_id=?
        ORDER BY tp.data DESC
    """, (uid,)).fetchall()
    db.close()
    return jsonify({"ok": True, "tentativas": [dict(r) for r in rows]})

# ── AVALIAÇÃO DE CURSO ────────────────────────────────────────────────────────
@app.route("/curso/<int:cid>/avaliar", methods=["POST"])
@login_required
def avaliar_curso(cid):
    uid = session["user_id"]
    data = request.get_json(force=True)
    nota = int(data.get("nota", 5))
    comentario = data.get("comentario", "").strip()
    db = get_db()
    db.execute(
        "INSERT OR REPLACE INTO avaliacoes_curso (aluno_id, curso_id, nota, comentario) VALUES (?,?,?,?)",
        (uid, cid, nota, comentario)
    )
    db.commit(); db.close()
    return jsonify({"ok": True})

# ── CERTIFICADO VERIFICÁVEL ───────────────────────────────────────────────────
@app.route("/certificado/<codigo>")
def verificar_certificado(codigo):
    db = get_db()
    cert = db.execute("""
        SELECT ct.*, u.nome AS aluno_nome, c.titulo AS curso_titulo,
               c.horas, u2.nome AS professor_nome
        FROM certificados ct
        JOIN usuarios u ON ct.aluno_id=u.id
        JOIN cursos c ON ct.curso_id=c.id
        LEFT JOIN usuarios u2 ON c.professor_id=u2.id
        WHERE ct.codigo=?
    """, (codigo,)).fetchone()
    db.close()
    if not cert:
        return render_template("404.html"), 404
    return render_template("certificado_verificar.html", cert=cert)

# ── DIPLOMA: agora emite certificado ─────────────────────────────────────────
@app.route("/diploma/<int:cid>/emitir", methods=["POST"])
@login_required
def emitir_diploma(cid):
    uid = session["user_id"]
    db = get_db()
    mat = db.execute("SELECT * FROM matriculas WHERE aluno_id=? AND curso_id=? AND concluido=1", (uid, cid)).fetchone()
    if not mat:
        db.close()
        return jsonify({"ok": False, "erro": "Curso não concluído."}), 400
    nota_row = db.execute("""
        SELECT tp.nota FROM tentativas_prova tp JOIN provas p ON tp.prova_id=p.id
        WHERE tp.aluno_id=? AND p.curso_id=? ORDER BY tp.nota DESC LIMIT 1
    """, (uid, cid)).fetchone()
    db.close()
    nota = nota_row["nota"] if nota_row else None
    codigo = gerar_certificado(uid, cid, nota)
    return jsonify({"ok": True, "codigo": codigo, "url": f"/certificado/{codigo}"})

# ── ADMIN: MATRICULAR ALUNO ───────────────────────────────────────────────────
@app.route("/admin/api/matricular", methods=["POST"])
@login_required
@admin_required
def admin_matricular():
    data = request.get_json(force=True)
    aluno_id = data.get("aluno_id")
    curso_id = data.get("curso_id")
    if not aluno_id or not curso_id:
        return jsonify({"ok": False, "erro": "aluno_id e curso_id obrigatórios."}), 400
    db = get_db()
    try:
        db.execute("INSERT OR IGNORE INTO matriculas (aluno_id, curso_id) VALUES (?,?)",
                   (aluno_id, curso_id))
        db.commit()
        curso_nome = db.execute("SELECT titulo FROM cursos WHERE id=?", (curso_id,)).fetchone()
        notificar(int(aluno_id), "matricula",
            "Nova matrícula!",
            f"Você foi matriculado em '{curso_nome['titulo'] if curso_nome else 'curso'}'.",
            "/aluno/dashboard")
        db.close()
        return jsonify({"ok": True})
    except Exception as e:
        db.close()
        return jsonify({"ok": False, "erro": str(e)}), 400

# ── ADMIN: RELATÓRIO GLOBAL ───────────────────────────────────────────────────
@app.route("/admin/api/relatorio")
@login_required
@admin_required
def admin_relatorio():
    db = get_db()
    matriculas_mes = db.execute("""
        SELECT strftime('%Y-%m', data_matricula) AS mes, COUNT(*) AS total
        FROM matriculas GROUP BY mes ORDER BY mes DESC LIMIT 12
    """).fetchall()
    conclusoes_curso = db.execute("""
        SELECT c.titulo, COUNT(*) AS concluidos
        FROM matriculas m JOIN cursos c ON m.curso_id=c.id
        WHERE m.concluido=1 GROUP BY c.id ORDER BY concluidos DESC
    """).fetchall()
    notas_dist = db.execute("""
        SELECT CASE
            WHEN nota >= 9 THEN '9-10'
            WHEN nota >= 7 THEN '7-8'
            WHEN nota >= 5 THEN '5-6'
            ELSE '0-4'
        END AS faixa, COUNT(*) AS total
        FROM tentativas_prova GROUP BY faixa
    """).fetchall()
    presenca_media = db.execute("""
        SELECT c.titulo,
            ROUND(AVG(CASE WHEN p.presente=1 THEN 100.0 ELSE 0 END), 1) AS media_pct
        FROM presencas p JOIN cursos c ON p.curso_id=c.id
        GROUP BY c.id ORDER BY media_pct DESC
    """).fetchall()
    evasao = db.execute("""
        SELECT COUNT(*) AS total FROM matriculas WHERE concluido=0
        AND data_matricula < datetime('now', '-30 days')
    """).fetchone()
    db.close()
    return jsonify({
        "ok": True,
        "matriculas_mes": [dict(r) for r in matriculas_mes],
        "conclusoes_curso": [dict(r) for r in conclusoes_curso],
        "notas_dist": [dict(r) for r in notas_dist],
        "presenca_media": [dict(r) for r in presenca_media],
        "evasao_30d": evasao["total"] if evasao else 0,
    })

# ── ADMIN: EXPORTAR CSV ───────────────────────────────────────────────────────
@app.route("/admin/exportar/<string:tipo>")
@login_required
@admin_required
def admin_exportar(tipo):
    import csv, io
    db = get_db()
    output = io.StringIO()
    w = csv.writer(output)
    if tipo == "alunos":
        rows = db.execute("""
            SELECT u.nome, u.email, u.criado_em,
                   COUNT(m.id) AS matriculas,
                   SUM(m.concluido) AS conclusoes
            FROM usuarios u LEFT JOIN matriculas m ON u.id=m.aluno_id
            WHERE u.tipo='aluno' GROUP BY u.id
        """).fetchall()
        w.writerow(["Nome","E-mail","Cadastro","Matrículas","Conclusões"])
    elif tipo == "presencas":
        rows = db.execute("""
            SELECT u.nome, c.titulo, p.data,
                   CASE WHEN p.presente=1 THEN 'Presente' ELSE 'Ausente' END
            FROM presencas p JOIN usuarios u ON p.aluno_id=u.id
            JOIN cursos c ON p.curso_id=c.id ORDER BY p.data DESC
        """).fetchall()
        w.writerow(["Aluno","Curso","Data","Status"])
    elif tipo == "notas":
        rows = db.execute("""
            SELECT u.nome, c.titulo, p.titulo AS prova, tp.nota, tp.data
            FROM tentativas_prova tp JOIN usuarios u ON tp.aluno_id=u.id
            JOIN provas p ON tp.prova_id=p.id JOIN cursos c ON p.curso_id=c.id
            ORDER BY tp.data DESC
        """).fetchall()
        w.writerow(["Aluno","Curso","Prova","Nota","Data"])
    else:
        db.close()
        return jsonify({"erro": "Tipo inválido"}), 400
    for row in rows:
        w.writerow(list(row))
    db.close()
    output.seek(0)
    from flask import Response
    return Response(
        output.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename=devora_{tipo}.csv"}
    )

# ── PROFESSOR: MATRICULAR ALUNO MANUALMENTE ───────────────────────────────────
@app.route("/professor/api/matricular", methods=["POST"])
@login_required
@professor_required
def prof_matricular_aluno():
    data = request.get_json(force=True)
    aluno_email = data.get("email", "").strip().lower()
    curso_id    = data.get("curso_id")
    db = get_db()
    aluno = db.execute(
        "SELECT * FROM usuarios WHERE lower(email)=? AND tipo='aluno'", (aluno_email,)
    ).fetchone()
    if not aluno:
        db.close()
        return jsonify({"ok": False, "erro": "Aluno não encontrado."}), 404
    try:
        db.execute("INSERT OR IGNORE INTO matriculas (aluno_id, curso_id) VALUES (?,?)",
                   (aluno["id"], curso_id))
        db.commit()
        notificar(aluno["id"], "matricula",
            "Nova matrícula!",
            f"Você foi matriculado pelo professor.",
            "/aluno/dashboard")
        db.close()
        return jsonify({"ok": True, "nome": aluno["nome"]})
    except Exception as e:
        db.close()
        return jsonify({"ok": False, "erro": str(e)}), 400

# ── PROFESSOR: RELATÓRIO DA TURMA ─────────────────────────────────────────────
@app.route("/professor/api/relatorio/<int:cid>")
@login_required
@professor_required
def prof_relatorio_turma(cid):
    db = get_db()
    notas = db.execute("""
        SELECT u.nome, tp.nota, tp.data
        FROM tentativas_prova tp JOIN usuarios u ON tp.aluno_id=u.id
        JOIN provas p ON tp.prova_id=p.id
        WHERE p.curso_id=? ORDER BY tp.nota DESC
    """, (cid,)).fetchall()
    presenca_geral = db.execute("""
        SELECT u.nome,
            SUM(p.presente) AS presencas,
            COUNT(p.id) AS total
        FROM presencas p JOIN usuarios u ON p.aluno_id=u.id
        WHERE p.curso_id=? GROUP BY u.id ORDER BY presencas DESC
    """, (cid,)).fetchall()
    db.close()
    return jsonify({
        "ok": True,
        "notas": [dict(r) for r in notas],
        "presenca_geral": [dict(r) for r in presenca_geral],
    })

@app.errorhandler(404)
def not_found(e): return render_template("404.html"), 404

@app.errorhandler(500)
def server_error(e): return render_template("404.html"), 500

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
