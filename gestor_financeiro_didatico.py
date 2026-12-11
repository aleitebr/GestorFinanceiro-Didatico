
"""
GESTOR FINANCEIRO - VERSÃO DIDÁTICA
===================================

Projeto desktop para Windows 11 feito apenas com recursos da biblioteca padrão:

- tkinter/ttk: interface gráfica;
- sqlite3: banco de dados local;
- csv: exportação dos lançamentos;
- datetime/calendar: datas e parcelamento.

COMO ESTUDAR ESTE ARQUIVO
-------------------------
1. Comece pela classe Database para entender tabelas, SQL e persistência.
2. Depois leia FinanceApp.build_ui para ver como a janela é organizada.
3. Estude os métodos refresh_* para observar como dados viram linhas da interface.
4. Por fim, leia os diálogos de cadastro e seus métodos save.

Os comentários explicam principalmente o "porquê". Para aprender melhor, faça uma
cópia do projeto, altere uma coisa por vez e execute novamente.
"""

import csv
import os
import sqlite3
import tkinter as tk
from calendar import monthrange
from datetime import date, datetime
from tkinter import filedialog, messagebox, ttk

# Constantes deixam configurações importantes reunidas em um único lugar.
APP_TITLE = "Gestor Financeiro - Versão Didática"
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "financas.db")


class Database:
    """Camada de acesso ao SQLite.

    Centralizar o SQL aqui evita espalhar detalhes do banco por toda a interface.
    Em projetos maiores, esta responsabilidade costuma ser dividida em repositórios.
    """
    def __init__(self, path=DB_PATH):
        # sqlite3.connect cria o arquivo automaticamente quando ele não existe.
        self.conn = sqlite3.connect(path)
        # Row permite acessar uma coluna pelo nome: registro['name'].
        self.conn.row_factory = sqlite3.Row
        # No SQLite, chaves estrangeiras precisam ser ativadas por conexão.
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.create_schema()

    def create_schema(self):
        """Cria tabelas e índices sem apagar dados existentes.

        IF NOT EXISTS torna esta operação segura em todas as inicializações.
        Os CHECKs também protegem os dados contra valores inválidos.
        """
        # executescript permite criar várias estruturas SQL de uma só vez.
        self.conn.executescript("""
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE COLLATE NOCASE,
            kind TEXT NOT NULL CHECK(kind IN ('Despesa','Receita','Ambos')) DEFAULT 'Despesa'
        );
        CREATE TABLE IF NOT EXISTS cards (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            bank TEXT,
            last4 TEXT,
            credit_limit REAL NOT NULL DEFAULT 0,
            closing_day INTEGER NOT NULL CHECK(closing_day BETWEEN 1 AND 31),
            due_day INTEGER NOT NULL CHECK(due_day BETWEEN 1 AND 31),
            active INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            description TEXT NOT NULL,
            amount REAL NOT NULL CHECK(amount >= 0),
            type TEXT NOT NULL CHECK(type IN ('Despesa','Receita')),
            expense_class TEXT NOT NULL CHECK(expense_class IN ('Fixa','Variável')),
            transaction_date TEXT NOT NULL,
            category_id INTEGER,
            payment_method TEXT NOT NULL,
            card_id INTEGER,
            installments INTEGER NOT NULL DEFAULT 1 CHECK(installments >= 1),
            installment_number INTEGER NOT NULL DEFAULT 1 CHECK(installment_number >= 1),
            parent_id INTEGER,
            notes TEXT,
            FOREIGN KEY(category_id) REFERENCES categories(id) ON DELETE SET NULL,
            FOREIGN KEY(card_id) REFERENCES cards(id) ON DELETE SET NULL,
            FOREIGN KEY(parent_id) REFERENCES transactions(id) ON DELETE SET NULL
        );
        CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(transaction_date);
        CREATE INDEX IF NOT EXISTS idx_transactions_card ON transactions(card_id);
        """)
        # Categorias iniciais tornam o programa útil já na primeira execução.
        for name, kind in [
            ('Alimentação','Despesa'), ('Moradia','Despesa'), ('Transporte','Despesa'),
            ('Saúde','Despesa'), ('Educação','Despesa'), ('Lazer','Despesa'),
            ('Assinaturas','Despesa'), ('Salário','Receita'), ('Outras receitas','Receita'),
            ('Outros','Ambos')]:
            self.conn.execute("INSERT OR IGNORE INTO categories(name,kind) VALUES(?,?)", (name, kind))
        self.conn.commit()

    def query(self, sql, params=()):
        """Executa uma consulta SELECT e devolve todas as linhas."""
        return self.conn.execute(sql, params).fetchall()

    def execute(self, sql, params=()):
        """Executa INSERT/UPDATE/DELETE e confirma a transação."""
        cur = self.conn.execute(sql, params)
        self.conn.commit()
        return cur.lastrowid

    def close(self):
        self.conn.close()


def money(value):
    """Formata um número no padrão monetário brasileiro."""
    value = float(value or 0)
    s = f"{value:,.2f}".replace(',', 'X').replace('.', ',').replace('X', '.')
    return f"R$ {s}"


def parse_money(text):
    """Converte textos como '1.234,56' para o float 1234.56."""
    cleaned = str(text).strip().replace('R$', '').replace(' ', '')
    if ',' in cleaned:
        cleaned = cleaned.replace('.', '').replace(',', '.')
    return float(cleaned)


def iso_date(text):
    """Converte DD/MM/AAAA para AAAA-MM-DD, formato fácil de ordenar no SQLite."""
    return datetime.strptime(text.strip(), '%d/%m/%Y').date().isoformat()


def br_date(text):
    """Converte a data armazenada pelo banco para o formato exibido ao usuário."""
    return datetime.strptime(text, '%Y-%m-%d').strftime('%d/%m/%Y')


def add_months(d, count):
    """Soma meses sem gerar datas impossíveis, como 31 de fevereiro."""
    month = d.month - 1 + count
    year = d.year + month // 12
    month = month % 12 + 1
    return date(year, month, min(d.day, monthrange(year, month)[1]))


class FinanceApp(tk.Tk):
    """Janela principal. Herdar de tk.Tk transforma a classe na aplicação gráfica."""
    def __init__(self):
        super().__init__()
        self.db = Database()
        self.title(APP_TITLE)
        self.geometry('1240x760')
        self.minsize(1050, 650)
        self.protocol('WM_DELETE_WINDOW', self.on_close)
        self.configure(bg='#eef2f7')
        self.selected_transaction = None
        self.selected_card = None
        self.selected_category = None
        self.setup_style()
        self.build_ui()
        self.refresh_all()

    def setup_style(self):
        """Define uma identidade visual reutilizável para os widgets ttk."""
        style = ttk.Style(self)
        try:
            style.theme_use('clam')
        except tk.TclError:
            pass
        style.configure('TFrame', background='#eef2f7')
        style.configure('Card.TFrame', background='white', relief='solid', borderwidth=1)
        style.configure('TLabel', background='#eef2f7', foreground='#1f2937', font=('Segoe UI', 10))
        style.configure('Title.TLabel', font=('Segoe UI Semibold', 22), foreground='#0f172a')
        style.configure('CardTitle.TLabel', background='white', font=('Segoe UI', 9), foreground='#64748b')
        style.configure('CardValue.TLabel', background='white', font=('Segoe UI Semibold', 18), foreground='#0f172a')
        style.configure('TButton', font=('Segoe UI Semibold', 9), padding=7)
        style.configure('Accent.TButton', foreground='white', background='#2563eb')
        style.map('Accent.TButton', background=[('active', '#1d4ed8')])
        style.configure('Treeview', rowheight=28, font=('Segoe UI', 9), background='white', fieldbackground='white')
        style.configure('Treeview.Heading', font=('Segoe UI Semibold', 9))
        style.configure('TNotebook', background='#eef2f7', borderwidth=0)
        style.configure('TNotebook.Tab', padding=(14, 8), font=('Segoe UI Semibold', 9))

    def build_ui(self):
        """Monta o cabeçalho e as quatro abas principais."""
        header = ttk.Frame(self, padding=(18, 14))
        header.pack(fill='x')
        ttk.Label(header, text='Gestor Financeiro', style='Title.TLabel').pack(side='left')
        ttk.Label(header, text='Cartões, despesas fixas e variáveis', foreground='#64748b').pack(side='left', padx=18, pady=(8,0))

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill='both', expand=True, padx=18, pady=(0,18))
        self.dashboard_tab = ttk.Frame(self.notebook, padding=12)
        self.transactions_tab = ttk.Frame(self.notebook, padding=12)
        self.cards_tab = ttk.Frame(self.notebook, padding=12)
        self.categories_tab = ttk.Frame(self.notebook, padding=12)
        self.notebook.add(self.dashboard_tab, text='Resumo')
        self.notebook.add(self.transactions_tab, text='Lançamentos')
        self.notebook.add(self.cards_tab, text='Cartões')
        self.notebook.add(self.categories_tab, text='Categorias')
        self.build_dashboard()
        self.build_transactions()
        self.build_cards()
        self.build_categories()

    def build_dashboard(self):
        """Cria filtros, indicadores e tabelas do resumo mensal."""
        filters = ttk.Frame(self.dashboard_tab)
        filters.pack(fill='x', pady=(0,10))
        ttk.Label(filters, text='Mês:').pack(side='left')
        self.summary_month = ttk.Combobox(filters, width=7, state='readonly', values=[f'{m:02d}' for m in range(1,13)])
        self.summary_month.set(f'{date.today().month:02d}')
        self.summary_month.pack(side='left', padx=(5,12))
        ttk.Label(filters, text='Ano:').pack(side='left')
        self.summary_year = ttk.Spinbox(filters, from_=2000, to=2100, width=8)
        self.summary_year.set(date.today().year)
        self.summary_year.pack(side='left', padx=(5,12))
        ttk.Button(filters, text='Atualizar', command=self.refresh_dashboard).pack(side='left')

        cards = ttk.Frame(self.dashboard_tab)
        cards.pack(fill='x')
        self.kpi_income = self.kpi(cards, 'Receitas do mês', 0)
        self.kpi_expense = self.kpi(cards, 'Despesas do mês', 1)
        self.kpi_balance = self.kpi(cards, 'Saldo do mês', 2)
        self.kpi_card = self.kpi(cards, 'Compras no cartão', 3)
        for i in range(4): cards.columnconfigure(i, weight=1)

        body = ttk.Panedwindow(self.dashboard_tab, orient='horizontal')
        body.pack(fill='both', expand=True, pady=(12,0))
        cat_frame = ttk.Frame(body, style='Card.TFrame', padding=10)
        card_frame = ttk.Frame(body, style='Card.TFrame', padding=10)
        body.add(cat_frame, weight=1); body.add(card_frame, weight=1)
        ttk.Label(cat_frame, text='Despesas por categoria', background='white', font=('Segoe UI Semibold', 11)).pack(anchor='w', pady=(0,8))
        self.category_tree = ttk.Treeview(cat_frame, columns=('category','amount'), show='headings')
        self.category_tree.heading('category', text='Categoria'); self.category_tree.heading('amount', text='Total')
        self.category_tree.column('category', width=220); self.category_tree.column('amount', width=120, anchor='e')
        self.category_tree.pack(fill='both', expand=True)
        ttk.Label(card_frame, text='Resumo dos cartões no mês', background='white', font=('Segoe UI Semibold', 11)).pack(anchor='w', pady=(0,8))
        self.card_summary_tree = ttk.Treeview(card_frame, columns=('card','limit','spent','available'), show='headings')
        for c,t,w in [('card','Cartão',180),('limit','Limite',110),('spent','Compras',110),('available','Disponível',110)]:
            self.card_summary_tree.heading(c,text=t); self.card_summary_tree.column(c,width=w,anchor='e' if c!='card' else 'w')
        self.card_summary_tree.pack(fill='both', expand=True)

    def kpi(self, parent, title, col):
        frame = ttk.Frame(parent, style='Card.TFrame', padding=14)
        frame.grid(row=0, column=col, sticky='nsew', padx=(0 if col==0 else 5, 0 if col==3 else 5))
        ttk.Label(frame, text=title, style='CardTitle.TLabel').pack(anchor='w')
        label = ttk.Label(frame, text='R$ 0,00', style='CardValue.TLabel')
        label.pack(anchor='w', pady=(4,0))
        return label

    def build_transactions(self):
        """Cria a barra de ações e a tabela de lançamentos."""
        top = ttk.Frame(self.transactions_tab)
        top.pack(fill='x', pady=(0,10))
        ttk.Button(top, text='Novo lançamento', style='Accent.TButton', command=self.new_transaction).pack(side='left')
        ttk.Button(top, text='Editar', command=self.edit_transaction).pack(side='left', padx=6)
        ttk.Button(top, text='Excluir', command=self.delete_transaction).pack(side='left')
        ttk.Button(top, text='Exportar CSV', command=self.export_csv).pack(side='left', padx=6)
        ttk.Label(top, text='Mês:').pack(side='left', padx=(25,5))
        self.filter_month = ttk.Combobox(top, width=7, state='readonly', values=['Todos']+[f'{m:02d}' for m in range(1,13)])
        self.filter_month.set(f'{date.today().month:02d}'); self.filter_month.pack(side='left')
        ttk.Label(top, text='Ano:').pack(side='left', padx=(10,5))
        self.filter_year = ttk.Spinbox(top, from_=2000, to=2100, width=8); self.filter_year.set(date.today().year); self.filter_year.pack(side='left')
        ttk.Button(top, text='Filtrar', command=self.refresh_transactions).pack(side='left', padx=6)
        cols = ('id','date','description','type','class','category','method','card','installment','amount')
        self.tx_tree = ttk.Treeview(self.transactions_tab, columns=cols, show='headings', selectmode='browse')
        headings = [('id','ID',45),('date','Data',85),('description','Descrição',230),('type','Tipo',80),('class','Classe',80),('category','Categoria',120),('method','Pagamento',110),('card','Cartão',130),('installment','Parcela',70),('amount','Valor',110)]
        for c,t,w in headings:
            self.tx_tree.heading(c,text=t); self.tx_tree.column(c,width=w,anchor='e' if c in ('id','amount') else 'w')
        sy = ttk.Scrollbar(self.transactions_tab, orient='vertical', command=self.tx_tree.yview)
        sx = ttk.Scrollbar(self.transactions_tab, orient='horizontal', command=self.tx_tree.xview)
        self.tx_tree.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        self.tx_tree.pack(fill='both', expand=True, side='left'); sy.pack(side='right',fill='y'); sx.pack(side='bottom',fill='x')
        self.tx_tree.bind('<Double-1>', lambda e: self.edit_transaction())

    def build_cards(self):
        """Cria a aba usada para cadastrar e consultar cartões."""
        top = ttk.Frame(self.cards_tab); top.pack(fill='x', pady=(0,10))
        ttk.Button(top,text='Novo cartão',style='Accent.TButton',command=self.new_card).pack(side='left')
        ttk.Button(top,text='Editar',command=self.edit_card).pack(side='left',padx=6)
        ttk.Button(top,text='Excluir',command=self.delete_card).pack(side='left')
        cols=('id','name','bank','last4','limit','closing','due','active')
        self.cards_tree=ttk.Treeview(self.cards_tab,columns=cols,show='headings')
        for c,t,w in [('id','ID',50),('name','Nome',180),('bank','Banco',160),('last4','Final',80),('limit','Limite',130),('closing','Fechamento',100),('due','Vencimento',100),('active','Ativo',80)]:
            self.cards_tree.heading(c,text=t); self.cards_tree.column(c,width=w,anchor='e' if c in ('id','limit','closing','due') else 'w')
        self.cards_tree.pack(fill='both',expand=True); self.cards_tree.bind('<Double-1>',lambda e:self.edit_card())

    def build_categories(self):
        """Cria a aba de manutenção das categorias."""
        top=ttk.Frame(self.categories_tab); top.pack(fill='x',pady=(0,10))
        ttk.Button(top,text='Nova categoria',style='Accent.TButton',command=self.new_category).pack(side='left')
        ttk.Button(top,text='Editar',command=self.edit_category).pack(side='left',padx=6)
        ttk.Button(top,text='Excluir',command=self.delete_category).pack(side='left')
        self.categories_tree=ttk.Treeview(self.categories_tab,columns=('id','name','kind'),show='headings')
        for c,t,w in [('id','ID',60),('name','Categoria',260),('kind','Uso',140)]:
            self.categories_tree.heading(c,text=t); self.categories_tree.column(c,width=w)
        self.categories_tree.pack(fill='both',expand=True); self.categories_tree.bind('<Double-1>',lambda e:self.edit_category())

    def refresh_all(self):
        self.refresh_transactions(); self.refresh_cards(); self.refresh_categories(); self.refresh_dashboard()

    def refresh_dashboard(self):
        """Consulta o mês selecionado e recalcula todos os indicadores."""
        try: year=int(self.summary_year.get()); month=int(self.summary_month.get())
        except ValueError: return
        # As datas são salvas como AAAA-MM-DD; por isso o prefixo seleciona o mês.
        prefix=f'{year:04d}-{month:02d}'
        rows=self.db.query("SELECT type,SUM(amount) total FROM transactions WHERE substr(transaction_date,1,7)=? GROUP BY type",(prefix,))
        totals={r['type']:r['total'] for r in rows}; income=totals.get('Receita',0); expense=totals.get('Despesa',0)
        card=self.db.query("SELECT COALESCE(SUM(amount),0) total FROM transactions WHERE substr(transaction_date,1,7)=? AND type='Despesa' AND card_id IS NOT NULL",(prefix,))[0]['total']
        self.kpi_income.config(text=money(income)); self.kpi_expense.config(text=money(expense)); self.kpi_balance.config(text=money(income-expense)); self.kpi_card.config(text=money(card))
        # Uma Treeview não se atualiza sozinha: limpamos antes de inserir dados novos.
        for item in self.category_tree.get_children(): self.category_tree.delete(item)
        cats=self.db.query("""SELECT COALESCE(c.name,'Sem categoria') category,SUM(t.amount) total FROM transactions t LEFT JOIN categories c ON c.id=t.category_id WHERE substr(t.transaction_date,1,7)=? AND t.type='Despesa' GROUP BY category ORDER BY total DESC""",(prefix,))
        for r in cats:self.category_tree.insert('', 'end', values=(r['category'],money(r['total'])))
        for item in self.card_summary_tree.get_children():self.card_summary_tree.delete(item)
        cards=self.db.query("""SELECT c.name,c.credit_limit,COALESCE(SUM(CASE WHEN substr(t.transaction_date,1,7)=? AND t.type='Despesa' THEN t.amount ELSE 0 END),0) spent FROM cards c LEFT JOIN transactions t ON t.card_id=c.id WHERE c.active=1 GROUP BY c.id ORDER BY c.name""",(prefix,))
        for r in cards:self.card_summary_tree.insert('', 'end', values=(r['name'],money(r['credit_limit']),money(r['spent']),money(r['credit_limit']-r['spent'])))

    def refresh_transactions(self):
        """Recarrega a Treeview aplicando os filtros de mês e ano."""
        for i in self.tx_tree.get_children(): self.tx_tree.delete(i)
        where=[]; params=[]
        if getattr(self,'filter_month',None):
            month=self.filter_month.get(); year=self.filter_year.get().strip()
            if month!='Todos': where.append("substr(t.transaction_date,1,7)=?"); params.append(f'{int(year):04d}-{int(month):02d}')
            elif year: where.append("substr(t.transaction_date,1,4)=?"); params.append(f'{int(year):04d}')
        clause='WHERE '+' AND '.join(where) if where else ''
        rows=self.db.query(f"""SELECT t.*,c.name category,cd.name card FROM transactions t LEFT JOIN categories c ON c.id=t.category_id LEFT JOIN cards cd ON cd.id=t.card_id {clause} ORDER BY t.transaction_date DESC,t.id DESC""",params)
        for r in rows:
            inst=f"{r['installment_number']}/{r['installments']}" if r['installments']>1 else '-'
            self.tx_tree.insert('', 'end', values=(r['id'],br_date(r['transaction_date']),r['description'],r['type'],r['expense_class'],r['category'] or '',r['payment_method'],r['card'] or '',inst,money(r['amount'])))

    def refresh_cards(self):
        for i in self.cards_tree.get_children(): self.cards_tree.delete(i)
        for r in self.db.query('SELECT * FROM cards ORDER BY active DESC,name'):
            self.cards_tree.insert('', 'end', values=(r['id'],r['name'],r['bank'] or '',r['last4'] or '',money(r['credit_limit']),r['closing_day'],r['due_day'],'Sim' if r['active'] else 'Não'))

    def refresh_categories(self):
        for i in self.categories_tree.get_children(): self.categories_tree.delete(i)
        for r in self.db.query('SELECT * FROM categories ORDER BY name'):
            self.categories_tree.insert('', 'end', values=(r['id'],r['name'],r['kind']))

    def selected_id(self, tree):
        # selection() devolve os identificadores internos das linhas selecionadas.
        sel=tree.selection()
        return int(tree.item(sel[0],'values')[0]) if sel else None

    def new_transaction(self): TransactionDialog(self, None)
    def edit_transaction(self):
        ident=self.selected_id(self.tx_tree)
        if ident: TransactionDialog(self, ident)
        else: messagebox.showinfo('Seleção','Selecione um lançamento.')
    def delete_transaction(self):
        ident=self.selected_id(self.tx_tree)
        if not ident:return messagebox.showinfo('Seleção','Selecione um lançamento.')
        if messagebox.askyesno('Confirmar','Excluir este lançamento?'):
            self.db.execute('DELETE FROM transactions WHERE id=?',(ident,)); self.refresh_all()

    def new_card(self): CardDialog(self,None)
    def edit_card(self):
        ident=self.selected_id(self.cards_tree)
        if ident:CardDialog(self,ident)
        else:messagebox.showinfo('Seleção','Selecione um cartão.')
    def delete_card(self):
        ident=self.selected_id(self.cards_tree)
        if not ident:return messagebox.showinfo('Seleção','Selecione um cartão.')
        if messagebox.askyesno('Confirmar','Excluir o cartão? Os lançamentos serão mantidos sem vínculo.'):
            self.db.execute('DELETE FROM cards WHERE id=?',(ident,));self.refresh_all()

    def new_category(self): CategoryDialog(self,None)
    def edit_category(self):
        ident=self.selected_id(self.categories_tree)
        if ident:CategoryDialog(self,ident)
        else:messagebox.showinfo('Seleção','Selecione uma categoria.')
    def delete_category(self):
        ident=self.selected_id(self.categories_tree)
        if not ident:return messagebox.showinfo('Seleção','Selecione uma categoria.')
        if messagebox.askyesno('Confirmar','Excluir a categoria? Os lançamentos serão mantidos sem categoria.'):
            self.db.execute('DELETE FROM categories WHERE id=?',(ident,));self.refresh_all()

    def export_csv(self):
        """Exporta os dados com ponto e vírgula, comum no Excel em português."""
        path=filedialog.asksaveasfilename(title='Exportar lançamentos',defaultextension='.csv',filetypes=[('CSV','*.csv')])
        if not path:return
        rows=self.db.query("""SELECT t.transaction_date,t.description,t.type,t.expense_class,c.name category,t.payment_method,cd.name card,t.installment_number,t.installments,t.amount,t.notes FROM transactions t LEFT JOIN categories c ON c.id=t.category_id LEFT JOIN cards cd ON cd.id=t.card_id ORDER BY t.transaction_date""")
        with open(path,'w',newline='',encoding='utf-8-sig') as f:
            w=csv.writer(f,delimiter=';');w.writerow(['Data','Descrição','Tipo','Classe','Categoria','Pagamento','Cartão','Parcela','Total parcelas','Valor','Observações'])
            for r in rows:w.writerow([br_date(r['transaction_date']),r['description'],r['type'],r['expense_class'],r['category'] or '',r['payment_method'],r['card'] or '',r['installment_number'],r['installments'],f"{r['amount']:.2f}".replace('.',','),r['notes'] or ''])
        messagebox.showinfo('Exportação','Arquivo CSV exportado com sucesso.')

    def on_close(self):
        self.db.close(); self.destroy()


class BaseDialog(tk.Toplevel):
    """Base comum para janelas modais de cadastro.

    A herança evita repetir configuração, alinhamento e botões em cada formulário.
    """
    def __init__(self,parent,title):
        super().__init__(parent)
        self.parent=parent
        self.title(title)
        self.resizable(False,False)
        self.transient(parent)
        # grab_set impede interação com a janela principal até fechar este diálogo.
        self.grab_set()
        self.frame=ttk.Frame(self,padding=16)
        self.frame.pack(fill='both',expand=True)
    def field(self,row,label,widget):
        ttk.Label(self.frame,text=label).grid(row=row,column=0,sticky='w',padx=(0,12),pady=5);widget.grid(row=row,column=1,sticky='ew',pady=5);return widget
    def finish(self,row,save):
        buttons=ttk.Frame(self.frame);buttons.grid(row=row,column=0,columnspan=2,sticky='e',pady=(14,0));ttk.Button(buttons,text='Cancelar',command=self.destroy).pack(side='right');ttk.Button(buttons,text='Salvar',style='Accent.TButton',command=save).pack(side='right',padx=8);self.frame.columnconfigure(1,weight=1)


class TransactionDialog(BaseDialog):
    """Formulário para incluir ou editar receitas e despesas."""
    def __init__(self,parent,ident):
        self.ident=ident;super().__init__(parent,'Editar lançamento' if ident else 'Novo lançamento');self.geometry('510x560')
        self.desc=tk.StringVar();self.amount=tk.StringVar();self.typ=tk.StringVar(value='Despesa');self.cls=tk.StringVar(value='Variável');self.dt=tk.StringVar(value=date.today().strftime('%d/%m/%Y'));self.method=tk.StringVar(value='Pix');self.installments=tk.StringVar(value='1');self.notes=tk.StringVar()
        self.categories=parent.db.query('SELECT id,name FROM categories ORDER BY name');self.cards=parent.db.query('SELECT id,name FROM cards WHERE active=1 ORDER BY name')
        self.category_map={r['name']:r['id'] for r in self.categories};self.card_map={r['name']:r['id'] for r in self.cards}
        self.field(0,'Descrição *',ttk.Entry(self.frame,textvariable=self.desc,width=38));self.field(1,'Valor *',ttk.Entry(self.frame,textvariable=self.amount))
        self.field(2,'Tipo',ttk.Combobox(self.frame,textvariable=self.typ,state='readonly',values=['Despesa','Receita']))
        self.field(3,'Classe',ttk.Combobox(self.frame,textvariable=self.cls,state='readonly',values=['Fixa','Variável']))
        self.field(4,'Data',ttk.Entry(self.frame,textvariable=self.dt))
        self.category=ttk.Combobox(self.frame,state='readonly',values=['']+list(self.category_map));self.field(5,'Categoria',self.category)
        self.field(6,'Pagamento',ttk.Combobox(self.frame,textvariable=self.method,state='readonly',values=['Dinheiro','Pix','Débito','Crédito','Boleto','Transferência','Outro']))
        self.card=ttk.Combobox(self.frame,state='readonly',values=['']+list(self.card_map));self.field(7,'Cartão',self.card)
        self.field(8,'Parcelas',ttk.Spinbox(self.frame,from_=1,to=120,textvariable=self.installments))
        self.field(9,'Observações',ttk.Entry(self.frame,textvariable=self.notes))
        ttk.Label(self.frame,text='Em uma compra parcelada, o valor informado será dividido entre as parcelas.',foreground='#64748b',wraplength=430).grid(row=10,column=0,columnspan=2,sticky='w',pady=(8,0))
        self.finish(11,self.save)
        if ident:self.load()
    def load(self):
        r=self.parent.db.query("""SELECT t.*,c.name category,cd.name card FROM transactions t LEFT JOIN categories c ON c.id=t.category_id LEFT JOIN cards cd ON cd.id=t.card_id WHERE t.id=?""",(self.ident,))[0]
        self.desc.set(r['description']);self.amount.set(str(r['amount']).replace('.',','));self.typ.set(r['type']);self.cls.set(r['expense_class']);self.dt.set(br_date(r['transaction_date']));self.method.set(r['payment_method']);self.installments.set(r['installments']);self.notes.set(r['notes'] or '');self.category.set(r['category'] or '');self.card.set(r['card'] or '')
    def save(self):
        """Valida campos e grava o lançamento no banco."""
        try:
            desc=self.desc.get().strip();amount=parse_money(self.amount.get());dt=iso_date(self.dt.get());inst=int(self.installments.get())
            if not desc or amount<0 or inst<1:raise ValueError
        except Exception:return messagebox.showerror('Dados inválidos','Informe descrição, valor, data no formato DD/MM/AAAA e parcelas válidas.',parent=self)
        cat=self.category_map.get(self.category.get());card=self.card_map.get(self.card.get());method=self.method.get()
        if method=='Crédito' and not card:return messagebox.showerror('Cartão obrigatório','Selecione o cartão da compra.',parent=self)
        if method!='Crédito':card=None
        if self.ident:
            self.parent.db.execute("""UPDATE transactions SET description=?,amount=?,type=?,expense_class=?,transaction_date=?,category_id=?,payment_method=?,card_id=?,installments=?,notes=? WHERE id=?""",(desc,amount,self.typ.get(),self.cls.get(),dt,cat,method,card,inst,self.notes.get().strip(),self.ident))
        else:
            # Cada parcela vira um registro próprio, permitindo relatórios mensais corretos.
            base=datetime.strptime(dt,'%Y-%m-%d').date();part=round(amount/inst,2);root_id=None
            for n in range(1,inst+1):
                # A última parcela absorve diferenças de arredondamento de centavos.
                value=part if n<inst else round(amount-part*(inst-1),2);d=add_months(base,n-1).isoformat()
                new_id=self.parent.db.execute("""INSERT INTO transactions(description,amount,type,expense_class,transaction_date,category_id,payment_method,card_id,installments,installment_number,parent_id,notes) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",(desc,value,self.typ.get(),self.cls.get(),d,cat,method,card,inst,n,root_id,self.notes.get().strip()))
                if root_id is None:root_id=new_id
        self.parent.refresh_all();self.destroy()


class CardDialog(BaseDialog):
    """Formulário de cadastro dos cartões de crédito."""
    def __init__(self,parent,ident):
        self.ident=ident;super().__init__(parent,'Editar cartão' if ident else 'Novo cartão');self.geometry('450x390')
        self.name=tk.StringVar();self.bank=tk.StringVar();self.last4=tk.StringVar();self.limit=tk.StringVar(value='0,00');self.closing=tk.StringVar(value='1');self.due=tk.StringVar(value='10');self.active=tk.BooleanVar(value=True)
        self.field(0,'Nome *',ttk.Entry(self.frame,textvariable=self.name));self.field(1,'Banco',ttk.Entry(self.frame,textvariable=self.bank));self.field(2,'Últimos 4 dígitos',ttk.Entry(self.frame,textvariable=self.last4));self.field(3,'Limite',ttk.Entry(self.frame,textvariable=self.limit));self.field(4,'Dia do fechamento',ttk.Spinbox(self.frame,from_=1,to=31,textvariable=self.closing));self.field(5,'Dia do vencimento',ttk.Spinbox(self.frame,from_=1,to=31,textvariable=self.due));self.field(6,'Ativo',ttk.Checkbutton(self.frame,variable=self.active));self.finish(7,self.save)
        if ident:self.load()
    def load(self):
        r=self.parent.db.query('SELECT * FROM cards WHERE id=?',(self.ident,))[0];self.name.set(r['name']);self.bank.set(r['bank'] or '');self.last4.set(r['last4'] or '');self.limit.set(str(r['credit_limit']).replace('.',','));self.closing.set(r['closing_day']);self.due.set(r['due_day']);self.active.set(bool(r['active']))
    def save(self):
        try:
            name=self.name.get().strip();limit=parse_money(self.limit.get());closing=int(self.closing.get());due=int(self.due.get())
            if not name or not 1<=closing<=31 or not 1<=due<=31:raise ValueError
        except Exception:return messagebox.showerror('Dados inválidos','Revise nome, limite e dias.',parent=self)
        vals=(name,self.bank.get().strip(),self.last4.get().strip()[-4:],limit,closing,due,int(self.active.get()))
        if self.ident:self.parent.db.execute('UPDATE cards SET name=?,bank=?,last4=?,credit_limit=?,closing_day=?,due_day=?,active=? WHERE id=?',vals+(self.ident,))
        else:self.parent.db.execute('INSERT INTO cards(name,bank,last4,credit_limit,closing_day,due_day,active) VALUES(?,?,?,?,?,?,?)',vals)
        self.parent.refresh_all();self.destroy()


class CategoryDialog(BaseDialog):
    """Formulário simples para categorias de receita ou despesa."""
    def __init__(self,parent,ident):
        self.ident=ident;super().__init__(parent,'Editar categoria' if ident else 'Nova categoria');self.geometry('410x210');self.name=tk.StringVar();self.kind=tk.StringVar(value='Despesa');self.field(0,'Nome *',ttk.Entry(self.frame,textvariable=self.name));self.field(1,'Uso',ttk.Combobox(self.frame,textvariable=self.kind,state='readonly',values=['Despesa','Receita','Ambos']));self.finish(2,self.save)
        if ident:
            r=parent.db.query('SELECT * FROM categories WHERE id=?',(ident,))[0];self.name.set(r['name']);self.kind.set(r['kind'])
    def save(self):
        name=self.name.get().strip()
        if not name:return messagebox.showerror('Dados inválidos','Informe o nome.',parent=self)
        try:
            if self.ident:self.parent.db.execute('UPDATE categories SET name=?,kind=? WHERE id=?',(name,self.kind.get(),self.ident))
            else:self.parent.db.execute('INSERT INTO categories(name,kind) VALUES(?,?)',(name,self.kind.get()))
        except sqlite3.IntegrityError:return messagebox.showerror('Categoria existente','Já existe uma categoria com este nome.',parent=self)
        self.parent.refresh_all();self.destroy()


# Este teste evita abrir a janela caso o arquivo seja apenas importado por outro módulo.
if __name__ == '__main__':
    FinanceApp().mainloop()
