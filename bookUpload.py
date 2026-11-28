import mariadb




def get_db_connection():
    conn = mariadb.connect(
        host="127.0.0.1",
        port=3306,
        user="rcm4yo",
        password="mariadb",
        database="NEA"
    )
    return conn


def upload(path):
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("insert into bookChapter (Book_ID, BookChapter, Text) values (?,?,?)")


    conn.commit()

    conn.close()
