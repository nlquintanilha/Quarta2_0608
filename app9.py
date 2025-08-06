import sqlite3
import streamlit as st
import pandas as pd
from datetime import datetime
import re
import hashlib
from typing import Optional

class BioinformaticaDB:
    """Classe para gerenciar o banco de dados SQLite com sistema de usuários"""
    
    def __init__(self, db_name="bioinformatica.db"):
        """
        Inicializa a conexão com o banco de dados
        Args:
            db_name (str): Nome do arquivo do banco de dados
        """
        self.db_name = db_name
        self.init_database()
    
    def get_connection(self):
        """Retorna uma conexão com o banco de dados"""
        return sqlite3.connect(self.db_name)
    
    def init_database(self):
        """Cria as tabelas do banco de dados se não existirem"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Tabela de usuários - NOVA
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                nome_completo TEXT NOT NULL,
                email TEXT,
                tipo_usuario TEXT DEFAULT 'pesquisador',
                data_criacao DATETIME DEFAULT CURRENT_TIMESTAMP,
                ultimo_acesso DATETIME,
                ativo BOOLEAN DEFAULT 1
            )
        ''')
        
        # Tabela de sessões - NOVA
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sessoes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usuario_id INTEGER,
                token_sessao TEXT UNIQUE,
                data_inicio DATETIME DEFAULT CURRENT_TIMESTAMP,
                data_fim DATETIME,
                ip_address TEXT,
                ativo BOOLEAN DEFAULT 1,
                FOREIGN KEY (usuario_id) REFERENCES usuarios (id)
            )
        ''')
        
        # Tabela de pacientes - MODIFICADA para incluir usuário
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS pacientes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                usuario_id INTEGER,
                data_cadastro DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (usuario_id) REFERENCES usuarios (id)
            )
        ''')
        
        # Tabela de sequências de DNA - MODIFICADA para incluir usuário
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sequencias_dna (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                paciente_id INTEGER,
                usuario_id INTEGER,
                sequencia_original TEXT NOT NULL,
                sequencia_rna TEXT,
                sequencia_aminoacidos TEXT,
                count_a INTEGER,
                count_t INTEGER,
                count_g INTEGER,
                count_c INTEGER,
                tamanho_sequencia INTEGER,
                data_analise DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (paciente_id) REFERENCES pacientes (id),
                FOREIGN KEY (usuario_id) REFERENCES usuarios (id)
            )
        ''')
        
        # Tabela de sequências de referência - MODIFICADA para incluir usuário
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sequencias_referencia (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome_referencia TEXT NOT NULL,
                sequencia TEXT NOT NULL,
                descricao TEXT,
                usuario_id INTEGER,
                publica BOOLEAN DEFAULT 0,
                data_criacao DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (usuario_id) REFERENCES usuarios (id)
            )
        ''')
        
        # Tabela de comparações - MODIFICADA para incluir usuário
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS comparacoes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sequencia_id INTEGER,
                referencia_id INTEGER,
                usuario_id INTEGER,
                diferencas_nucleotideos INTEGER,
                diferencas_aminoacidos INTEGER,
                porcentagem_similaridade REAL,
                detalhes_diferencas TEXT,
                data_comparacao DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (sequencia_id) REFERENCES sequencias_dna (id),
                FOREIGN KEY (referencia_id) REFERENCES sequencias_referencia (id),
                FOREIGN KEY (usuario_id) REFERENCES usuarios (id)
            )
        ''')
        
        # Criar usuário administrador padrão se não existir
        cursor.execute("SELECT COUNT(*) FROM usuarios WHERE username = 'admin'")
        if cursor.fetchone()[0] == 0:
            admin_password = self.hash_password("admin123")
            cursor.execute('''
                INSERT INTO usuarios (username, password_hash, nome_completo, email, tipo_usuario)
                VALUES (?, ?, ?, ?, ?)
            ''', ("admin", admin_password, "Administrador do Sistema", "admin@bioinformatica.com", "admin"))
        
        conn.commit()
        conn.close()
    
    def hash_password(self, password: str) -> str:
        """
        Cria hash seguro da senha usando SHA-256 com salt
        Args:
            password (str): Senha em texto plano
        Returns:
            str: Hash da senha
        """
        # Salt fixo para simplificar (em produção, usar salt único por usuário)
        salt = "bioinformatica_salt_2024"
        return hashlib.sha256((password + salt).encode()).hexdigest()
    
    def criar_usuario(self, username: str, password: str, nome_completo: str, 
                     email: str = None, tipo_usuario: str = "pesquisador") -> bool:
        """
        Cria um novo usuário no sistema
        Args:
            username (str): Nome de usuário único
            password (str): Senha em texto plano
            nome_completo (str): Nome completo do usuário
            email (str): Email do usuário
            tipo_usuario (str): Tipo do usuário (admin, pesquisador)
        Returns:
            bool: True se criado com sucesso, False caso contrário
        """
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            password_hash = self.hash_password(password)
            
            cursor.execute('''
                INSERT INTO usuarios (username, password_hash, nome_completo, email, tipo_usuario)
                VALUES (?, ?, ?, ?, ?)
            ''', (username, password_hash, nome_completo, email, tipo_usuario))
            
            conn.commit()
            conn.close()
            return True
            
        except sqlite3.IntegrityError:
            # Username já existe
            return False
        except Exception:
            return False
    
    def autenticar_usuario(self, username: str, password: str) -> Optional[dict]:
        """
        Autentica um usuário no sistema
        Args:
            username (str): Nome de usuário
            password (str): Senha
        Returns:
            dict: Dados do usuário se autenticado, None caso contrário
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        
        password_hash = self.hash_password(password)
        
        cursor.execute('''
            SELECT id, username, nome_completo, email, tipo_usuario, ativo
            FROM usuarios 
            WHERE username = ? AND password_hash = ? AND ativo = 1
        ''', (username, password_hash))
        
        resultado = cursor.fetchone()
        
        if resultado:
            # Atualizar último acesso
            cursor.execute('''
                UPDATE usuarios SET ultimo_acesso = CURRENT_TIMESTAMP 
                WHERE id = ?
            ''', (resultado[0],))
            conn.commit()
            
            # Retornar dados do usuário
            usuario = {
                'id': resultado[0],
                'username': resultado[1],
                'nome_completo': resultado[2],
                'email': resultado[3],
                'tipo_usuario': resultado[4],
                'ativo': resultado[5]
            }
            conn.close()
            return usuario
        
        conn.close()
        return None
    
    def inserir_paciente(self, nome: str, usuario_id: int) -> int:
        """
        Insere um novo paciente no banco de dados
        Args:
            nome (str): Nome do paciente
            usuario_id (int): ID do usuário que criou o registro
        Returns:
            int: ID do paciente inserido
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO pacientes (nome, usuario_id) VALUES (?, ?)", (nome, usuario_id))
        paciente_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return paciente_id
    
    def inserir_sequencia_dna(self, paciente_id: int, usuario_id: int, sequencia_original: str, 
                             sequencia_rna: str, sequencia_aminoacidos: str, count_a: int, 
                             count_t: int, count_g: int, count_c: int) -> int:
        """
        Insere uma nova sequência de DNA no banco de dados
        Args:
            paciente_id (int): ID do paciente
            usuario_id (int): ID do usuário
            sequencia_original (str): Sequência de DNA original
            sequencia_rna (str): RNA mensageiro correspondente
            sequencia_aminoacidos (str): Sequência de aminoácidos
            count_a, count_t, count_g, count_c (int): Contagem de nucleotídeos
        Returns:
            int: ID da sequência inserida
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO sequencias_dna 
            (paciente_id, usuario_id, sequencia_original, sequencia_rna, sequencia_aminoacidos,
             count_a, count_t, count_g, count_c, tamanho_sequencia)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (paciente_id, usuario_id, sequencia_original, sequencia_rna, sequencia_aminoacidos,
              count_a, count_t, count_g, count_c, len(sequencia_original)))
        
        sequencia_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return sequencia_id
    
    def inserir_referencia(self, nome_referencia: str, sequencia: str, descricao: str, 
                          usuario_id: int, publica: bool = False) -> int:
        """
        Insere uma nova sequência de referência
        Args:
            nome_referencia (str): Nome da referência
            sequencia (str): Sequência de DNA
            descricao (str): Descrição
            usuario_id (int): ID do usuário
            publica (bool): Se a referência é pública
        Returns:
            int: ID da referência inserida
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO sequencias_referencia (nome_referencia, sequencia, descricao, usuario_id, publica)
            VALUES (?, ?, ?, ?, ?)
        ''', (nome_referencia, sequencia, descricao, usuario_id, publica))
        ref_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return ref_id
    
    def inserir_comparacao(self, sequencia_id: int, referencia_id: int, usuario_id: int, 
                          diferencas_nucleotideos: int, diferencas_aminoacidos: int, 
                          porcentagem_similaridade: float, detalhes: str):
        """
        Insere uma nova comparação no banco de dados
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO comparacoes 
            (sequencia_id, referencia_id, usuario_id, diferencas_nucleotideos, 
             diferencas_aminoacidos, porcentagem_similaridade, detalhes_diferencas)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (sequencia_id, referencia_id, usuario_id, diferencas_nucleotideos,
              diferencas_aminoacidos, porcentagem_similaridade, detalhes))
        conn.commit()
        conn.close()
    
    def get_referencias_usuario(self, usuario_id: int) -> pd.DataFrame:
        """
        Retorna referências disponíveis para o usuário (próprias + públicas)
        """
        conn = self.get_connection()
        query = '''
            SELECT * FROM sequencias_referencia 
            WHERE usuario_id = ? OR publica = 1
            ORDER BY nome_referencia
        '''
        df = pd.read_sql_query(query, conn, params=(usuario_id,))
        conn.close()
        return df
    
    def get_dados_usuario(self, usuario_id: int) -> pd.DataFrame:
        """
        Retorna dados das análises do usuário específico
        """
        conn = self.get_connection()
        query = '''
            SELECT 
                p.nome as paciente,
                s.sequencia_original,
                s.count_a, s.count_t, s.count_g, s.count_c,
                s.tamanho_sequencia,
                s.data_analise,
                COALESCE(c.porcentagem_similaridade, 0) as similaridade,
                COALESCE(c.diferencas_nucleotideos, 0) as diferencas_nt
            FROM pacientes p
            LEFT JOIN sequencias_dna s ON p.id = s.paciente_id
            LEFT JOIN comparacoes c ON s.id = c.sequencia_id
            WHERE s.usuario_id = ?
            ORDER BY s.data_analise DESC
        '''
        df = pd.read_sql_query(query, conn, params=(usuario_id,))
        conn.close()
        return df

class AnaliseSequencias:
    """Classe para análise de sequências de DNA - Mantida igual"""
    
    # Dicionário para tradução de códons (código genético)
    CODIGO_GENETICO = {
        'TTT': 'F', 'TTC': 'F', 'TTA': 'L', 'TTG': 'L',
        'TCT': 'S', 'TCC': 'S', 'TCA': 'S', 'TCG': 'S',
        'TAT': 'Y', 'TAC': 'Y', 'TAA': '*', 'TAG': '*',
        'TGT': 'C', 'TGC': 'C', 'TGA': '*', 'TGG': 'W',
        'CTT': 'L', 'CTC': 'L', 'CTA': 'L', 'CTG': 'L',
        'CCT': 'P', 'CCC': 'P', 'CCA': 'P', 'CCG': 'P',
        'CAT': 'H', 'CAC': 'H', 'CAA': 'Q', 'CAG': 'Q',
        'CGT': 'R', 'CGC': 'R', 'CGA': 'R', 'CGG': 'R',
        'ATT': 'I', 'ATC': 'I', 'ATA': 'I', 'ATG': 'M',
        'ACT': 'T', 'ACC': 'T', 'ACA': 'T', 'ACG': 'T',
        'AAT': 'N', 'AAC': 'N', 'AAA': 'K', 'AAG': 'K',
        'AGT': 'S', 'AGC': 'S', 'AGA': 'R', 'AGG': 'R',
        'GTT': 'V', 'GTC': 'V', 'GTA': 'V', 'GTG': 'V',
        'GCT': 'A', 'GCC': 'A', 'GCA': 'A', 'GCG': 'A',
        'GAT': 'D', 'GAC': 'D', 'GAA': 'E', 'GAG': 'E',
        'GGT': 'G', 'GGC': 'G', 'GGA': 'G', 'GGG': 'G'
    }
    
    @staticmethod
    def validar_sequencia_dna(sequencia):
        """
        Valida se a sequência contém apenas nucleotídeos válidos (A, T, G, C)
        Args:
            sequencia (str): Sequência de DNA
        Returns:
            bool: True se válida, False caso contrário
        """
        # Remove espaços e converte para maiúsculo
        sequencia = sequencia.strip().upper()
        # Verifica se contém apenas A, T, G, C
        return bool(re.match(r'^[ATGC]+$', sequencia))
    
    @staticmethod
    def contar_nucleotideos(sequencia):
        """
        Conta a quantidade de cada nucleotídeo na sequência
        Args:
            sequencia (str): Sequência de DNA
        Returns:
            dict: Dicionário com a contagem de cada nucleotídeo
        """
        sequencia = sequencia.upper()
        return {
            'A': sequencia.count('A'),
            'T': sequencia.count('T'),
            'G': sequencia.count('G'),
            'C': sequencia.count('C')
        }
    
    @staticmethod
    def dna_para_rna(sequencia_dna):
        """
        Converte sequência de DNA para RNA mensageiro (transcrição)
        Args:
            sequencia_dna (str): Sequência de DNA
        Returns:
            str: Sequência de RNA mensageiro
        """
        # Transcrição: T → U, mas mantemos como T para simplificar a tradução
        return sequencia_dna.upper()
    
    @staticmethod
    def rna_para_aminoacidos(sequencia_rna):
        """
        Traduz sequência de RNA para aminoácidos
        Args:
            sequencia_rna (str): Sequência de RNA
        Returns:
            str: Sequência de aminoácidos
        """
        aminoacidos = []
        # Traduz de 3 em 3 nucleotídeos (códons)
        for i in range(0, len(sequencia_rna) - 2, 3):
            codon = sequencia_rna[i:i+3]
            if codon in AnaliseSequencias.CODIGO_GENETICO:
                aminoacido = AnaliseSequencias.CODIGO_GENETICO[codon]
                # Para na primeira ocorrência de códon de parada (*)
                if aminoacido == '*':
                    break
                aminoacidos.append(aminoacido)
        
        return ''.join(aminoacidos)
    
    @staticmethod
    def comparar_sequencias(seq1, seq2):
        """
        Compara duas sequências e calcula as diferenças
        Args:
            seq1 (str): Primeira sequência
            seq2 (str): Segunda sequência
        Returns:
            tuple: (diferenças, porcentagem_similaridade, detalhes)
        """
        # Ajusta o tamanho das sequências para o menor tamanho
        tamanho_min = min(len(seq1), len(seq2))
        seq1_ajustada = seq1[:tamanho_min]
        seq2_ajustada = seq2[:tamanho_min]
        
        diferencas = 0
        posicoes_diferentes = []
        
        # Compara nucleotídeo por nucleotídeo
        for i in range(tamanho_min):
            if seq1_ajustada[i] != seq2_ajustada[i]:
                diferencas += 1
                posicoes_diferentes.append({
                    'posicao': i + 1,
                    'seq1': seq1_ajustada[i],
                    'seq2': seq2_ajustada[i]
                })
        
        # Calcula porcentagem de similaridade
        porcentagem_similaridade = ((tamanho_min - diferencas) / tamanho_min) * 100
        
        # Cria detalhes das diferenças
        detalhes = f"Diferenças em {len(posicoes_diferentes)} posições: "
        if posicoes_diferentes:
            detalhes += ", ".join([f"pos {d['posicao']}: {d['seq1']}→{d['seq2']}" 
                                 for d in posicoes_diferentes[:10]])  # Mostra apenas as primeiras 10
            if len(posicoes_diferentes) > 10:
                detalhes += f" e mais {len(posicoes_diferentes) - 10} diferenças..."
        
        return diferencas, porcentagem_similaridade, detalhes

class AutenticacaoManager:
    """Classe para gerenciar autenticação e sessões do Streamlit"""
    
    @staticmethod
    def init_session_state():
        """Inicializa o estado da sessão do Streamlit"""
        if 'authenticated' not in st.session_state:
            st.session_state.authenticated = False
        if 'usuario' not in st.session_state:
            st.session_state.usuario = None
    
    @staticmethod
    def fazer_login(db: BioinformaticaDB, username: str, password: str) -> bool:
        """
        Realiza o login do usuário
        Args:
            db: Instância do banco de dados
            username: Nome de usuário
            password: Senha
        Returns:
            bool: True se login bem-sucedido
        """
        usuario = db.autenticar_usuario(username, password)
        if usuario:
            st.session_state.authenticated = True
            st.session_state.usuario = usuario
            return True
        return False
    
    @staticmethod
    def fazer_logout():
        """Realiza logout do usuário"""
        st.session_state.authenticated = False
        st.session_state.usuario = None
        st.rerun()
    
    @staticmethod
    def verificar_autenticacao() -> bool:
        """Verifica se o usuário está autenticado"""
        return st.session_state.get('authenticated', False)
    
    @staticmethod
    def get_usuario_atual() -> Optional[dict]:
        """Retorna dados do usuário atual"""
        return st.session_state.get('usuario')

def tela_login(db: BioinformaticaDB):
    """Tela de login do sistema"""
    
    st.markdown("""
    <div style='text-align: center; padding: 2rem 0;'>
        <h1>🧬 Sistema de Análise de DNA</h1>
        <h3>Plataforma de Bioinformática</h3>
        <p>Faça login para acessar as análises</p>
    </div>
    """, unsafe_allow_html=True)
    
    # Duas colunas para centralizar o formulário
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col2:
        # Tabs para Login e Registro
        tab_login, tab_registro = st.tabs(["🔑 Login", "📝 Criar Conta"])
        
        with tab_login:
            st.subheader("Acesso ao Sistema")
            
            with st.form("form_login"):
                username = st.text_input("👤 Usuário:", placeholder="Digite seu usuário")
                password = st.text_input("🔒 Senha:", type="password", placeholder="Digite sua senha")
                
                col_btn1, col_btn2 = st.columns(2)
                with col_btn1:
                    login_btn = st.form_submit_button("🚀 Entrar", type="primary", use_container_width=True)
                with col_btn2:
                    demo_btn = st.form_submit_button("🔬 Demo (admin)", use_container_width=True)
                
                if login_btn:
                    if username and password:
                        if AutenticacaoManager.fazer_login(db, username, password):
                            st.success("✅ Login realizado com sucesso!")
                            st.rerun()
                        else:
                            st.error("❌ Usuário ou senha incorretos!")
                    else:
                        st.error("❌ Preencha usuário e senha!")
                
                if demo_btn:
                    if AutenticacaoManager.fazer_login(db, "admin", "admin123"):
                        st.success("✅ Acesso demo realizado!")
                        st.rerun()
        
        with tab_registro:
            st.subheader("Criar Nova Conta")
            
            with st.form("form_registro"):
                novo_username = st.text_input("👤 Usuário:", placeholder="Escolha um nome de usuário único")
                nova_senha = st.text_input("🔒 Senha:", type="password", placeholder="Digite uma senha segura")
                confirmar_senha = st.text_input("🔒 Confirmar Senha:", type="password", placeholder="Confirme sua senha")
                nome_completo = st.text_input("👨‍🔬 Nome Completo:", placeholder="Seu nome completo")
                email = st.text_input("📧 Email:", placeholder="seu.email@exemplo.com")
                
                registro_btn = st.form_submit_button("📝 Criar Conta", type="primary", use_container_width=True)
                
                if registro_btn:
                    if not all([novo_username, nova_senha, confirmar_senha, nome_completo]):
                        st.error("❌ Preencha todos os campos obrigatórios!")
                    elif nova_senha != confirmar_senha:
                        st.error("❌ Senhas não coincidem!")
                    elif len(nova_senha) < 6:
                        st.error("❌ Senha deve ter pelo menos 6 caracteres!")
                    else:
                        if db.criar_usuario(novo_username, nova_senha, nome_completo, email):
                            st.success("✅ Conta criada com sucesso! Faça login na aba anterior.")
                        else:
                            st.error("❌ Erro ao criar conta. Usuário pode já existir.")
    
    # Informações de demonstração
    with st.expander("ℹ️ Informações do Sistema"):
        st.markdown("""
        **Conta Demonstração:**
        - **Usuário:** admin
        - **Senha:** admin123
        
        **Funcionalidades:**
        - ✅ Análise de sequências de DNA
        - ✅ Transcrição e tradução
        - ✅ Comparação com referências
        - ✅ Banco de dados personalizado
        - ✅ Histórico de análises
        """)

def main():
    """Função principal da aplicação Streamlit"""
    
    # Configuração da página
    st.set_page_config(
        page_title="Sistema de Análise de DNA",
        page_icon="🧬",
        layout="wide"
    )
    
    # Inicializa banco de dados e autenticação
    db = BioinformaticaDB()
    AutenticacaoManager.init_session_state()
    
    # Verifica se usuário está autenticado
    if not AutenticacaoManager.verificar_autenticacao():
        tela_login(db)
        return
    
    # Usuário autenticado - Interface principal
    usuario = AutenticacaoManager.get_usuario_atual()
    
    # Header com informações do usuário
    st.markdown(f"""
    <div style='background: linear-gradient(90deg, #667eea 0%, #764ba2 100%); 
                padding: 1rem; border-radius: 10px; margin-bottom: 2rem;'>
        <div style='display: flex; justify-content: space-between; align-items: center;'>
            <div>
                <h1 style='color: white; margin: 0;'>🧬 Sistema de Análise de DNA</h1>
                <p style='color: #e0e6ff; margin: 0;'>Bem-vindo(a), {usuario['nome_completo']} ({usuario['tipo_usuario']})</p>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    # Botão de logout na sidebar
    with st.sidebar:
        st.markdown("### 👤 Usuário Logado")
        st.write(f"**Nome:** {usuario['nome_completo']}")
        st.write(f"**Usuário:** {usuario['username']}")
        st.write(f"**Tipo:** {usuario['tipo_usuario']}")
        
        if st.button("🚪 Logout", type="secondary", use_container_width=True):
            AutenticacaoManager.fazer_logout()
        
        st.divider()
    
    # Sidebar com opções
    st.sidebar.title("📋 Menu Principal")
    opcao = st.sidebar.selectbox(
        "Escolha uma opção:",
        ["🔬 Análise de Nova Sequência", "📚 Adicionar Sequência de Referência", 
         "📊 Visualizar Meus Dados", "👥 Gerenciar Sistema"] if usuario['tipo_usuario'] == 'admin' else 
         ["🔬 Análise de Nova Sequência", "📚 Adicionar Sequência de Referência", "📊 Visualizar Meus Dados"]
    )
    
    if opcao == "🔬 Análise de Nova Sequência":
        st.header("🔬 Nova Análise de Sequência")
        
        # Formulário para entrada de dados
        with st.form("form_analise"):
            col1, col2 = st.columns(2)
            
            with col1:
                nome_paciente = st.text_input("👤 Nome do Paciente:", placeholder="Ex: Maria Silva")
                
            with col2:
                st.write("") # Espaçamento
            
            sequencia_dna = st.text_area(
                "🧬 Sequência de DNA:",
                placeholder="Ex: ATGAAATTTGGCATCGTAGCC",
                height=100,
                help="Digite apenas nucleotídeos válidos: A, T, G, C"
            )
            
            # Seleção da sequência de referência
            referencias_df = db.get_referencias_usuario(usuario['id'])
            
            if not referencias_df.empty:
                referencia_selecionada = st.selectbox(
                    "📖 Sequência de Referência para Comparação:",
                    options=referencias_df['id'].tolist(),
                    format_func=lambda x: referencias_df[referencias_df['id'] == x]['nome_referencia'].iloc[0]
                )
            else:
                st.warning("⚠️ Nenhuma sequência de referência encontrada. Adicione uma primeiro!")
                referencia_selecionada = None
            
            # Botão de análise
            submitted = st.form_submit_button("🔬 Realizar Análise", type="primary")
            
            if submitted:
                # Validações
                if not nome_paciente.strip():
                    st.error("❌ Nome do paciente é obrigatório!")
                    return
                
                if not sequencia_dna.strip():
                    st.error("❌ Sequência de DNA é obrigatória!")
                    return
                
                sequencia_dna = sequencia_dna.strip().upper()
                
                if not AnaliseSequencias.validar_sequencia_dna(sequencia_dna):
                    st.error("❌ Sequência de DNA inválida! Use apenas A, T, G, C")
                    return
                
                # Realizar análises
                with st.spinner("🧪 Realizando análises..."):
                    # 1. Inserir paciente
                    paciente_id = db.inserir_paciente(nome_paciente, usuario['id'])
                    
                    # 2. Análises da sequência
                    contagem = AnaliseSequencias.contar_nucleotideos(sequencia_dna)
                    sequencia_rna = AnaliseSequencias.dna_para_rna(sequencia_dna)
                    sequencia_aminoacidos = AnaliseSequencias.rna_para_aminoacidos(sequencia_rna)
                    
                    # 3. Inserir sequência no banco
                    sequencia_id = db.inserir_sequencia_dna(
                        paciente_id, usuario['id'], sequencia_dna, sequencia_rna, sequencia_aminoacidos,
                        contagem['A'], contagem['T'], contagem['G'], contagem['C']
                    )
                    
                    # 4. Comparação com referência (se disponível)
                    if referencia_selecionada:
                        conn = db.get_connection()
                        referencia = pd.read_sql_query(
                            "SELECT * FROM sequencias_referencia WHERE id = ?", 
                            conn, params=(referencia_selecionada,)
                        )
                        conn.close()
                        
                        if not referencia.empty:
                            seq_ref = referencia.iloc[0]['sequencia']
                            diferencas_nt, similaridade, detalhes = AnaliseSequencias.comparar_sequencias(
                                sequencia_dna, seq_ref
                            )
                            
                            # Comparação de aminoácidos
                            aa_ref = AnaliseSequencias.rna_para_aminoacidos(seq_ref)
                            diferencas_aa, _, _ = AnaliseSequencias.comparar_sequencias(
                                sequencia_aminoacidos, aa_ref
                            )
                            
                            # Inserir comparação no banco
                            db.inserir_comparacao(
                                sequencia_id, referencia_selecionada, usuario['id'], diferencas_nt,
                                diferencas_aa, similaridade, detalhes
                            )
                
                st.success("✅ Análise realizada com sucesso!")
                
                # Exibir resultados
                st.subheader("📊 Resultados da Análise")
                
                col1, col2 = st.columns(2)
                
                with col1:
                    st.markdown("### ℹ️ Informações Gerais")
                    st.write(f"**Paciente:** {nome_paciente}")
                    st.write(f"**ID do Paciente:** {paciente_id}")
                    st.write(f"**Tamanho da Sequência:** {len(sequencia_dna)} nucleotídeos")
                    st.write(f"**Analisado por:** {usuario['nome_completo']}")
                    
                    st.markdown("### 🧮 Contagem de Nucleotídeos")
                    for nucleotideo, quantidade in contagem.items():
                        porcentagem = (quantidade / len(sequencia_dna)) * 100
                        st.write(f"**{nucleotideo}:** {quantidade} ({porcentagem:.1f}%)")
                
                with col2:
                    st.markdown("### 🧬 Sequências")
                    st.write(f"**DNA:** `{sequencia_dna[:50]}{'...' if len(sequencia_dna) > 50 else ''}`")
                    st.write(f"**RNA:** `{sequencia_rna[:50]}{'...' if len(sequencia_rna) > 50 else ''}`")
                    st.write(f"**Aminoácidos:** `{sequencia_aminoacidos[:30]}{'...' if len(sequencia_aminoacidos) > 30 else ''}`")
                    
                    if referencia_selecionada and 'similaridade' in locals():
                        st.markdown("### 🔍 Comparação com Referência")
                        st.write(f"**Similaridade:** {similaridade:.2f}%")
                        st.write(f"**Diferenças (nucleotídeos):** {diferencas_nt}")
                        st.write(f"**Diferenças (aminoácidos):** {diferencas_aa}")
    
    elif opcao == "📚 Adicionar Sequência de Referência":
        st.header("📚 Adicionar Sequência de Referência")
        
        with st.form("form_referencia"):
            col1, col2 = st.columns(2)
            
            with col1:
                nome_ref = st.text_input("📖 Nome da Referência:", placeholder="Ex: Gene BRCA1 Wild Type")
                descricao = st.text_area("📝 Descrição:", placeholder="Descrição da sequência de referência")
            
            with col2:
                if usuario['tipo_usuario'] == 'admin':
                    publica = st.checkbox("🌍 Tornar Pública", help="Sequências públicas ficam disponíveis para todos os usuários")
                else:
                    publica = False
                    st.info("ℹ️ Suas sequências ficam privadas (apenas você pode ver)")
            
            sequencia_ref = st.text_area("🧬 Sequência de DNA:", height=150, placeholder="Cole aqui a sequência de referência")
            
            submitted = st.form_submit_button("➕ Adicionar Referência", type="primary")
            
            if submitted:
                if not nome_ref.strip() or not sequencia_ref.strip():
                    st.error("❌ Nome e sequência são obrigatórios!")
                    return
                
                sequencia_ref = sequencia_ref.strip().upper()
                
                if not AnaliseSequencias.validar_sequencia_dna(sequencia_ref):
                    st.error("❌ Sequência de DNA inválida! Use apenas A, T, G, C")
                    return
                
                # Inserir no banco
                ref_id = db.inserir_referencia(nome_ref, sequencia_ref, descricao, usuario['id'], publica)
                
                st.success(f"✅ Sequência de referência '{nome_ref}' adicionada com sucesso! (ID: {ref_id})")
                
                # Mostrar estatísticas da referência adicionada
                contagem_ref = AnaliseSequencias.contar_nucleotideos(sequencia_ref)
                
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    st.metric("Adenina (A)", contagem_ref['A'])
                with col2:
                    st.metric("Timina (T)", contagem_ref['T'])
                with col3:
                    st.metric("Guanina (G)", contagem_ref['G'])
                with col4:
                    st.metric("Citosina (C)", contagem_ref['C'])
    
    elif opcao == "📊 Visualizar Meus Dados":
        st.header("📊 Visualização dos Meus Dados")
        
        # Dados do usuário atual
        dados = db.get_dados_usuario(usuario['id'])
        
        if not dados.empty:
            # Métricas resumo
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                st.metric("🧬 Total de Análises", len(dados))
            with col2:
                st.metric("👥 Pacientes Únicos", dados['paciente'].nunique())
            with col3:
                avg_similarity = dados['similaridade'].mean()
                st.metric("📈 Similaridade Média", f"{avg_similarity:.1f}%")
            with col4:
                avg_length = dados['tamanho_sequencia'].mean()
                st.metric("📏 Tamanho Médio", f"{avg_length:.0f} bp")
            
            st.subheader("📋 Tabela de Análises")
            
            # Exibir tabela com filtros
            col_filter1, col_filter2 = st.columns(2)
            
            with col_filter1:
                pacientes_filtro = st.multiselect(
                    "Filtrar por Paciente:",
                    options=dados['paciente'].unique().tolist(),
                    default=dados['paciente'].unique().tolist()
                )
            
            with col_filter2:
                min_similarity = st.slider("Similaridade Mínima (%)", 0, 100, 0)
            
            # Aplicar filtros
            dados_filtrados = dados[
                (dados['paciente'].isin(pacientes_filtro)) & 
                (dados['similaridade'] >= min_similarity)
            ]
            
            # Exibir tabela filtrada
            st.dataframe(
                dados_filtrados[['paciente', 'tamanho_sequencia', 'count_a', 'count_t', 
                               'count_g', 'count_c', 'similaridade', 'data_analise']],
                use_container_width=True,
                column_config={
                    "paciente": "👤 Paciente",
                    "tamanho_sequencia": "📏 Tamanho",
                    "count_a": "🅰️ A",
                    "count_t": "🇹 T", 
                    "count_g": "🇬 G",
                    "count_c": "🇨 C",
                    "similaridade": "📈 Similaridade (%)",
                    "data_analise": "📅 Data"
                }
            )
            
            # Gráficos
            st.subheader("📈 Análises Gráficas")
            
            col1, col2 = st.columns(2)
            
            with col1:
                # Gráfico de barras - Composição média
                st.markdown("**Composição Média de Nucleotídeos**")
                composicao_media = {
                    'A': dados_filtrados['count_a'].mean(),
                    'T': dados_filtrados['count_t'].mean(),
                    'G': dados_filtrados['count_g'].mean(),
                    'C': dados_filtrados['count_c'].mean()
                }
                
                st.bar_chart(composicao_media)
            
            with col2:
                # Distribuição de similaridades
                st.markdown("**Distribuição de Similaridades**")
                st.line_chart(dados_filtrados.set_index('paciente')['similaridade'])
            
            # Minhas referências
            st.subheader("📚 Minhas Sequências de Referência")
            referencias_df = db.get_referencias_usuario(usuario['id'])
            referencias_proprias = referencias_df[referencias_df['usuario_id'] == usuario['id']]
            
            if not referencias_proprias.empty:
                st.dataframe(
                    referencias_proprias[['nome_referencia', 'descricao', 'publica', 'data_criacao']],
                    use_container_width=True,
                    column_config={
                        "nome_referencia": "📖 Nome",
                        "descricao": "📝 Descrição",
                        "publica": "🌍 Pública",
                        "data_criacao": "📅 Criada em"
                    }
                )
            else:
                st.info("📚 Você ainda não criou sequências de referência.")
        
        else:
            st.info("📊 Nenhum dado encontrado. Realize algumas análises primeiro!")
    
    elif opcao == "👥 Gerenciar Sistema" and usuario['tipo_usuario'] == 'admin':
        st.header("👥 Gerenciamento do Sistema")
        
        tab1, tab2, tab3 = st.tabs(["👤 Usuários", "📊 Estatísticas", "🗄️ Dados Globais"])
        
        with tab1:
            st.subheader("Lista de Usuários")
            
            # Buscar todos os usuários
            conn = db.get_connection()
            usuarios_df = pd.read_sql_query("""
                SELECT id, username, nome_completo, email, tipo_usuario, 
                       data_criacao, ultimo_acesso, ativo
                FROM usuarios ORDER BY data_criacao DESC
            """, conn)
            conn.close()
            
            st.dataframe(
                usuarios_df,
                use_container_width=True,
                column_config={
                    "username": "👤 Usuário",
                    "nome_completo": "👨‍🔬 Nome Completo",
                    "email": "📧 Email",
                    "tipo_usuario": "🏷️ Tipo",
                    "data_criacao": "📅 Criado em",
                    "ultimo_acesso": "🕐 Último Acesso",
                    "ativo": "✅ Ativo"
                }
            )
        
        with tab2:
            st.subheader("Estatísticas do Sistema")
            
            conn = db.get_connection()
            
            # Estatísticas gerais
            stats = {}
            stats['total_usuarios'] = pd.read_sql_query("SELECT COUNT(*) as count FROM usuarios", conn).iloc[0]['count']
            stats['total_pacientes'] = pd.read_sql_query("SELECT COUNT(*) as count FROM pacientes", conn).iloc[0]['count']
            stats['total_sequencias'] = pd.read_sql_query("SELECT COUNT(*) as count FROM sequencias_dna", conn).iloc[0]['count']
            stats['total_referencias'] = pd.read_sql_query("SELECT COUNT(*) as count FROM sequencias_referencia", conn).iloc[0]['count']
            stats['total_comparacoes'] = pd.read_sql_query("SELECT COUNT(*) as count FROM comparacoes", conn).iloc[0]['count']
            
            conn.close()
            
            col1, col2, col3, col4, col5 = st.columns(5)
            
            with col1:
                st.metric("👥 Usuários", stats['total_usuarios'])
            with col2:
                st.metric("🧑‍⚕️ Pacientes", stats['total_pacientes'])
            with col3:
                st.metric("🧬 Sequências", stats['total_sequencias'])
            with col4:
                st.metric("📚 Referências", stats['total_referencias'])
            with col5:
                st.metric("🔍 Comparações", stats['total_comparacoes'])
        
        with tab3:
            st.subheader("Dados Globais do Sistema")
            
            # Todos os dados do sistema
            conn = db.get_connection()
            query_global = '''
                SELECT 
                    u.nome_completo as usuario,
                    p.nome as paciente,
                    s.tamanho_sequencia,
                    s.count_a, s.count_t, s.count_g, s.count_c,
                    COALESCE(c.porcentagem_similaridade, 0) as similaridade,
                    s.data_analise
                FROM usuarios u
                JOIN sequencias_dna s ON u.id = s.usuario_id
                JOIN pacientes p ON s.paciente_id = p.id
                LEFT JOIN comparacoes c ON s.id = c.sequencia_id
                ORDER BY s.data_analise DESC
            '''
            dados_globais = pd.read_sql_query(query_global, conn)
            conn.close()
            
            if not dados_globais.empty:
                st.dataframe(dados_globais, use_container_width=True)
                
                # Análise global
                st.subheader("📈 Análises Globais")
                
                col1, col2 = st.columns(2)
                
                with col1:
                    st.markdown("**Atividade por Usuário**")
                    atividade_usuario = dados_globais.groupby('usuario').size()
                    st.bar_chart(atividade_usuario)
                
                with col2:
                    st.markdown("**Distribuição de Tamanhos de Sequência**")
                    st.line_chart(dados_globais[['tamanho_sequencia']])
            else:
                st.info("📊 Nenhum dado global encontrado.")

# Execução da aplicação
if __name__ == "__main__":
    main()
    