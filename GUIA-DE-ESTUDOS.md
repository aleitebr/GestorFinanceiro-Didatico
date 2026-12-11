# Gestor Financeiro - Guia de estudos

Esta versão mantém as funções da aplicação original, mas acrescenta comentários e explicações para quem está aprendendo **Python, Tkinter e SQLite**.

## Como executar no Windows 11

1. Instale Python 3.11 ou superior e marque `Add Python to PATH` durante a instalação.
2. Extraia todo o conteúdo do arquivo ZIP.
3. Dê dois cliques em `iniciar.bat`.
4. O arquivo `financas.db` será criado na mesma pasta na primeira execução.

Nenhuma biblioteca externa é necessária.

## Ordem sugerida de estudo

1. **Imports e constantes:** veja quais módulos da biblioteca padrão são utilizados.
2. **Classe `Database`:** aprenda conexão, criação de tabelas, chaves estrangeiras, índices e comandos parametrizados.
3. **Funções auxiliares:** estude formatação monetária, conversão de datas e soma de meses.
4. **Classe `FinanceApp`:** acompanhe a criação da janela, das abas, dos botões e das tabelas.
5. **Métodos `refresh_*`:** observe como consultas SQL alimentam a interface.
6. **Classes de diálogo:** veja como formulários validam e salvam informações.
7. **Parcelamento:** acompanhe o laço que divide uma compra e cria uma linha para cada mês.

## Conceitos usados

- **Programação orientada a objetos:** classes, herança e métodos.
- **Eventos:** botões chamam funções por meio do argumento `command`.
- **Widgets:** `Frame`, `Label`, `Button`, `Entry`, `Combobox`, `Treeview` e `Notebook`.
- **CRUD:** criar, consultar, atualizar e excluir registros.
- **SQL parametrizado:** valores são enviados separadamente do comando, evitando concatenação insegura.
- **Relacionamentos:** lançamentos podem referenciar categorias e cartões por chave estrangeira.
- **Persistência local:** o SQLite guarda tudo em um único arquivo.

## Exercícios progressivos

1. Mude as cores e os textos da interface.
2. Acrescente uma coluna `telefone` ao cadastro de cartões apenas como exercício de formulário e banco.
3. Crie um filtro por categoria na aba de lançamentos.
4. Mostre o total das linhas filtradas.
5. Adicione uma confirmação antes de fechar a aplicação.
6. Implemente uma tela de contas recorrentes.
7. Crie uma rotina de backup do arquivo `financas.db`.

## Cuidados importantes

- Faça uma cópia de `financas.db` antes de modificar o esquema das tabelas.
- Valores monetários usam `REAL` por simplicidade didática. Em sistemas financeiros de produção, é comum armazenar centavos como inteiro ou usar tipos decimais apropriados.
- Este projeto é local e educacional: não acessa bancos nem operadoras de cartão.
- Não guarde número completo de cartão, senha ou código de segurança.

## Criar um executável opcional

O código não precisa de executável para funcionar. Como etapa posterior de estudo, instale o PyInstaller e execute:

```bat
python -m pip install pyinstaller
pyinstaller --noconsole --onefile --name GestorFinanceiroDidatico gestor_financeiro_didatico.py
```

O executável será criado na pasta `dist`.
