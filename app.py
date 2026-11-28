from flask import Flask, render_template, abort, send_file, request, session, redirect, url_for#, Flask-mail
import mariadb
import sys
from bs4 import BeautifulSoup
import os
import urllib.parse
import zipfile
import xml.etree.ElementTree as ET
import io
import mimetypes
from pathlib import Path
from werkzeug.security import generate_password_hash, check_password_hash
import re
import json


app = Flask(__name__)
app.config['SECRET_KEY'] = 'secret-key-123'

#a few custom errors
def EmailAlreadyExistsError(Exception):
    def __init__(self,messages, errors):
        super().__init__(messages)
        
        self.errors = errors


#classes:
class user:
    def __init__(self, username: str, email: str, hashedPassword: str, isAuthor: bool):
        self.isVerified = False # email has not yet been verified
        """
        if not isinstance(username, str): # this works better than type() as it accepts subclasses of string. 
            raise ValueError("Username is not a string")
        elif not isinstance(email, str):
            raise ValueError("Email is not a string")
        elif not isinstance(password, str):
            raise ValueError("Password is not a string")
        elif type(isAuthor) is not bool:
            raise ValueError("IsAuthor is not a bool")
        """ 
        if self.passwordStrength() < 50:
            raise passwordStrength
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            conn.execute(
                "SELECT * FROM user WHERE email = ? ", 
                (email,) # checking that the email to sign up hasn't already been used
            )      
            othersWithSameEmail = cursor.fetchone()
            if othersWithSameEmail:
                raise EmailAlreadyExistsError("This email already exists. If this is you, go to the log in screen and sign in, so you can start using the site :D")
        except Exception as e:
            print(f"ERROR ERROR checking the database for duplicate user: {e}")
            raise e

    def passwordStrength(password):
        upper = re.search("[A-Z]", password)
        lower = re.search("[a-z]", password)
        special = re.search("[^A-Za-z0-9]", password) # all other characters 
        numbers = re.search("[0-9]", password)
        strength = 0
        if upper:
            strength += 3.258 # ln(26)
        if lower:
            strength += 3.258 # ln(26)
        if special:
            strength += 3.497 # ln(33)
        if numbers:
            strength += 2.303 # ln(10)
     
        return strength*len(self.password)

    def verifyPassword(self):
        if self.passwordStrength() < 100:
          pass

class author(user):
    def __init__(self):
        super().__init__()
        pass


def get_db_connection():
    conn = mariadb.connect(
        host="127.0.0.1",
        port=3306,
        user="rcm4yo",
        password="mariadb",
        database="NEA"
    )
    return conn

def passwordStrength(password):
    upper = re.search("[A-Z]", password)
    lower = re.search("[a-z]", password)
    special = re.search("[^A-Za-z0-9]", password) # all other characters 
    numbers = re.search("[0-9]", password)
    strength = 0
    if upper:
        strength += 3.258 # ln(26)
    if lower:
        strength += 3.258 # ln(26)
    if special:
        strength += 3.497 # ln(33)
    if numbers:
        strength += 2.303 # ln(10)
     
    return strength*len(password)




def parse_epub(path):
    container_xml = open(f"{path}/META-INF/container.xml","r").read()
    if not container_xml:
        return None, f"no container_xml found: searched at {path}/META-INF/container.xml"
    
    container_tree = ET.fromstring(container_xml)
    rootfile = None
    
    for elem in container_tree.iter():
       
        if 'full-path' in elem.attrib:
            rootfile = elem.attrib['full-path']
            break  
    if not rootfile:
        return None, f"rootfile not in container.xml. container.xml contents:\n \"{container_xml}\"\n\n use inspect mode to view it."
    
    """"
    for index, item in enumerate(items):
    
        soup = BeautifulSoup(item.get_content(), 'html.parser')
        page_breaks = soup.find(span)
        title_tag = soup.find(['h1', 'h2', 'h3', 'title'])
        if title_tag:
            title_text = title_tag.get_text().strip()
        else:
            title_text = f"Section {index + 1}"
        chapters.append({'index': index, 'title': title_text})
        
        
    if chapter_index < 0 or chapter_index >= len(items):
        chapter_index = 0
    """
    opf = open(f"{path}/{rootfile}", "r").read()
    opf_contents = ET.fromstring(opf)
    chapters = []

    for tag in opf_contents.iter():
        if 'itemref' in tag.tag:
           for chap in opf_contents.iter():
               if chap.tag.endswith('item') and chap.attrib['id'] == tag.attrib['idref']:
                   chapters.append(chap.attrib['href'])
   #now that we have teh entire list of chapters, we can iterate through and upload to the database
   #i need to figure out how to run it only on upload, and tehn refer to the database every time 
   #the outer for loop goes through the items listed in the spine, and the inner for loop finds teh associated file position and appends it to the chapters array. 
   #this will only be done once, when uploading a book, then it will be more easily accesible from the database
    return chapters, None

    
# Lets you read book obviously like what
@app.route('/book/<int:book_id>/read/')
@app.route('/book/<int:book_id>/read/<int:chapter_index>')
@app.route('/book/<int:book_id>/read/<path:chapter_path>')

def read_book(book_id, chapter_path=None, chapter_index=0):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM books WHERE Book_ID = ?", (book_id,))
        bookStuff = cursor.fetchone()
    except Exception as e:
        return f"<!doctype html><h1>404</h1> <br> {e}"
    finally:
        cursor.close()
        conn.close()

    if not bookStuff:
        abort(404, description="book not in database?")

    path = os.path.join("books", str(book_id))
    if not os.path.exists(path):
        return f"<h3>404 epub file not found!!!!!!!!!!!!!</h3><p>cant find epub at <b>{path}</b></p>", 404

    chapters, err = parse_epub(path)
    if err:
        return err, 404 # i wanted to separate eht parsing into its own function, so i used this method to forward the errors

    if chapter_index > len(chapters) - 1:
        chapter_index = len(chapters) - 1
    if chapter_index < 0:
        chapter_index = 0
    if chapter_path:
        if 'html' not in chapter_path:
            return redirect(f"/book/{book_id}/{chapter_path}")
        else:
            matches = [chapter for chapter in chapters if chapter_path in chapter]
            if matches:
                chapter_index = chapters.index(matches[0])
            else:
                return f"chapter, \"{chapter_path}\" not found in chapters : \n{chapters}", 404
    with open(f"{path}/{chapters[chapter_index]}","r") as b:
        chapter_html = b.read()
        chapter_html = chapter_html.replace("../images", "images")
    
    return render_template(
        'reader.html',
        book=bookStuff,
        chapters=chapters,
        current_chapter=chapter_html,
        current_index=chapter_index
    )

@app.route('/')
def index():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT Book_ID, Name, Tags, Author_ID, NumViews, AverageRating FROM books;")
    bookInfo = cursor.fetchall()
    authorNames = []
    for book in bookInfo:
        # book[3] is the Author_ID from the tuple
        #MariaDB [NEA]> select Username from user where User_ID = 1;
        cursor.execute("SELECT Username FROM user WHERE User_ID = ?;", (book[3],))
        row = cursor.fetchone()
        print(row[0])
        authorNames.append(row[0])
    conn.close()
    return render_template('index.html', bookInfo=zip(bookInfo, authorNames))

#log in page:
@app.route('/login')
def log_in_page():
    if 'user_id' not in session:
        return render_template('login.html')
    else:
        return redirect(url_for('index'))

@app.route('/login_verify', methods=['POST'])
def login():
    
    conn = get_db_connection()
    cursor = conn.cursor()

    username_input = request.form.get('username')
    password_input = request.form.get('password')
    if not username_input or not password_input:
        conn.close()
        return "no username or no password given?", 400
    cursor.execute("SELECT user_id, hashed_password FROM user WHERE username = ?", (username_input,))
    user = cursor.fetchone()
    if user and check_password_hash(user[1], password_input):
        session['user_id'] = user[0]
        cursor.close()
        conn.close()
        return redirect(url_for('index'))
    else:
        conn.close()
        cursor.close()
        gap = generate_password_hash(password_input)
        return f"Access DENIED !!!!", 403
    
  

#signup page:
@app.route('/signup')
@app.route('/signup/<message>')
def sign_up_page(message=""):
    if 'user_id' not in session:      
        return render_template('signup.html', message=message)
    else:
        return redirect(url_for('index'))


@app.route('/signup_verify', methods=['POST'])
def signup():
    email = request.form.get('email')
    username_input = request.form.get('username')
    password_input = request.form.get('password')
    isAuthor = request.form.get('isAuthor')
    if user.passwordStrength(password_input) < 100:
        return redirect(url_for('sign_up_page', message=f"Password strength is only {passwordStrength(password_input)}: not strong enough"))
    # this is an arbitrary boundary from my testing. i will make javascript so that the website dynamically shows the strength of the password. and greys out the submit button.
    conn = get_db_connection()
    cursor = conn.cursor()
    password = generate_password_hash(password_input)
    cursor.execute(
        "INSERT INTO user (email, username, hashed_password, IsAuthor) VALUES (?, ?, ?, ?)", 
        (email, username_input,password,isAuthor,)
    )
    conn.commit()
    conn.close()
    return redirect(url_for('log_in_page'))

@app.route('/signout')
def sign_out():
    session.pop('user_id', None)
    return redirect(url_for('log_in_page'))


# Display book info
@app.route('/book/<int:book_id>')
def book_detail(book_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM books WHERE Book_ID = ?", (book_id,))
    book = cursor.fetchone() 
    conn.close()
    
    if not book:
        abort(404, description="404 book not found :O")
    
    return render_template('bookDetails.html', book=book)

@app.route('/book/<int:book_id>/<path:path>')
def asset(book_id, path):
    if 'html' in path:
        return redirect(f"/book/{book_id}/read/{path}")
    path = f"books/{book_id}/{path}"
    
    if not os.path.exists(path):
        return f"Asset at \"{path}\" not found :/", 404
    if "NEA/books" not in os.path.realpath(os.path.abspath(path)):
        return "Access denied", 403
    #preventing people from somehow injecting file paths into the url, to access unauthorised info. 
    return send_file(path)    
    
@app.route("/upload_book", methods=["GET", "POST"])
def upload_book():
    if request.method == "GET":
        return render_template("book_upload.html")
    print(f"sesion is {session}")

    if 'user_id' not in session: # checking that the user has an account before letting them upload a book
        return "401, make an author account lil man. then you can upload your own books :)", 401
    epub_file = request.files["epub_file"]
    name = request.form["name"]
    
    
    raw_tags = request.form.get("tags", "").strip()

    if raw_tags.startswith("["):
        tags = raw_tags
    elif raw_tags:
        tags = json.dumps([t.strip() for t in raw_tags.split(",") if t.strip()])
    else:
        tags = json.dumps([]) # handles the tags with import jason, cleans them up a bit

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT IsAuthor FROM user WHERE User_ID = ?",
        (session['user_id'],)
    )
    IsAuthor = cursor.fetchone() # checking that, even if they have an account, the account is an author account
    print(f"session user id is \"{session['user_id']}\"")
    if not IsAuthor[0]:
        return "you're not an author lil man. make an author account to start making your own books :)", 401
    print(f"is author is {IsAuthor}")
    cursor.execute(
        "INSERT INTO books (Name, Tags, Author_ID) VALUES (?, ?, ?)", # adds the user into the database, with a secure method of insertion
        (name, tags, IsAuthor),
    )
    conn.commit()
    book_id = cursor.lastrowid
    conn.close()
    
    extract_path = os.path.join("books", str(book_id))
    os.makedirs(extract_path, exist_ok=True) # CAREFULLY makes a directory and stores the epub

    temp_epub_path = os.path.join(extract_path, "upload.epub")
    epub_file.save(temp_epub_path)

    with zipfile.ZipFile(temp_epub_path, "r") as zip_ref:
        zip_ref.extractall(extract_path)

    os.remove(temp_epub_path)

    chapters, err = parse_epub(extract_path)
    if err:
        return err, 400

    return redirect(f"/book/{book_id}")    

if __name__ == '__main__':
    app.run()

