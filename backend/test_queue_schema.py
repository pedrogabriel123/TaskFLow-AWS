import sqlite3

from app.database import init_db, DATABASE_PATH


print("Inicializando banco...")
init_db()

connection = sqlite3.connect(DATABASE_PATH)

print("\nVerificando estrutura da tabela task_queue:")

columns = connection.execute("""
    PRAGMA table_info(task_queue)
""").fetchall()

for column in columns:
    print(column)

print("\nVerificando foreign keys:")

foreign_keys = connection.execute("""
    PRAGMA foreign_key_list(task_queue)
""").fetchall()

for fk in foreign_keys:
    print(fk)

connection.close()

print("\nTESTE DA ESTRUTURA DA FILA CONCLUÍDO!")