from flask import Flask, render_template, abort, send_file, request, session, redirect, url_for#, Flask-mail
import mariadb
import sysfrom pathlib import Path
import json
import math
import os
import posixpath
import re
import xml.etree.ElementTree as ET
import zipfile

from bs4 import BeautifulSoup
from flask import (
    Flask,
    abort,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
import mariadb
from werkzeug.security import check_password_hash, generate_password_hash


app = Flask(__name__)
app.config["SECRET_KEY"] = "secret-key-123"


# a few custom errors, uses inheritance:

class ValidationError(Exception):
    def __init__(self, message, errors=None):
        super().__init__(message)
        self.errors = errors or []


class PasswordStrengthError(ValidationError):
    pass


class UserNotFoundError(ValidationError):
    pass


class EmailAlreadyExistsError(ValidationError):
    pass


class BadEpubError(ValidationError):
    pass


def getDbConnection():
    return mariadb.connect(
        host="127.0.0.1",
        port=3306,
        user="rcm4yo",
        password="mariadb",
        database="NEA",
    )


#main classes

class user:
    def __init__(
        self,
        username: str,
        email: str,
        hashedPassword: str,
        bio: str = None,
        pfppath: str = "uploads/avatars/default.png",
        userId: int = None,
        ranking: int = None,
        tags: dict[str, float] | str = None,
    ):
        self.isVerified = False
        self.bio = bio
        self.userId = userId
        self.ranking = ranking
        self.tags = tags
        self.pfppath = pfppath
        self.email = email
        self.username = username
        self.hashedPassword = hashedPassword
        self.isAuthor = False

    @classmethod
    def passwordStrength(cls, password: str) -> float:
        if not password:
            return 0.0
        strength = 0.0
        if re.search("[A-Z]", password):
            strength += 3.258
        if re.search("[a-z]", password):
            strength += 3.258
        if re.search("[^A-Za-z0-9]", password):
            strength += 3.497
        if re.search("[0-9]", password):
            strength += 2.303
        return strength * len(password)

    @classmethod
    def fromRow(cls, userRow):
        if not userRow:
            return None
        targetClass = author if userRow[4] else cls
        return targetClass(
            userId=userRow[0],
            username=userRow[1],
            ranking=userRow[2],
            email=userRow[3],
            tags=userRow[5],
            hashedPassword=userRow[6],
            bio=userRow[7],
            pfppath=userRow[8],
        )

    @classmethod
    def retrieveUserDetails(
        cls,
        inputType: str,
        userId: int = None,
        username: str = None,
        email: str = None,
    ):
        mode = (inputType or "").upper()
        if mode == "I":
            if not userId:
                return None, ValueError("No user id found. Did you mean 'i'?")
            username, email = None, None
        elif mode == "N":
            if not username:
                return None, ValueError("No username found. Did you mean 'n'?")
            userId, email = None, None
        elif mode == "E":
            if not email:
                return None, ValueError("No email found. Did you mean 'e'?")
            userId, username = None, None
        else:
            return None, ValueError(
                "Unrecognised input type. Choose from 'e' for email, 'n' for username, 'i' for userId."
            )

        conn = None
        cursor = None
        try:
            conn = getDbConnection()
            cursor = conn.cursor()

            if userId is not None:
                cursor.execute("SELECT * FROM user WHERE user_id = ?", (userId,))
                userDetails = cursor.fetchone()
                if not userDetails:
                    raise UserNotFoundError("This user_id is not associated with a user")
                return cls.fromRow(userDetails), None

            if username is not None:
                cursor.execute("SELECT * FROM user WHERE username = ?", (username,))
                userDetails = cursor.fetchone()
                if not userDetails:
                    raise UserNotFoundError("This username is not associated with a user")
                return cls.fromRow(userDetails), None

            cursor.execute("SELECT * FROM user WHERE email = ?", (email,))
            userDetails = cursor.fetchone()
            if not userDetails:
                raise UserNotFoundError("This email is not associated with a user")
            return cls.fromRow(userDetails), None
        except Exception as e:
            print(f"Error retrieving user details: {e}")
            return None, e
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def upload(self):
        conn = None
        cursor = None
        try:
            existingUser, err = user.retrieveUserDetails("e", email=self.email)
            if err and not isinstance(err, UserNotFoundError):
                raise err
            if existingUser:
                raise EmailAlreadyExistsError(
                    "This email is already associated with an account.",
                    {"email": self.email},
                )

            conn = getDbConnection()
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO user (username, email, hashedPassword, isAuthor) VALUES (?, ?, ?, ?)",
                (self.username, self.email, self.hashedPassword, self.isAuthor),
            )
            conn.commit()
            self.userId = cursor.lastrowid
            return self, None
        except EmailAlreadyExistsError as e:
            print(f"Email already exists during sign up: {e}")
            return None, e
        except mariadb.Error as e:
            if conn:
                conn.rollback()
            print(f"Database error while signing up: {e}")
            return None, e
        except Exception as e:
            if conn:
                conn.rollback()
            print(f"Error signing up: {e}")
            return None, e
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()


class author(user):
    def __init__(
        self,
        username: str,
        email: str,
        hashedPassword: str,
        bio: str = None,
        pfppath: str = "uploads/avatars/default.png",
        userId: int = None,
        ranking: int = None,
        tags: dict[str, float] | str = None,
    ):
        super().__init__(username, email, hashedPassword, bio, pfppath, userId, ranking, tags)
        self.isAuthor = True


class book:
    def __init__(
        self,
        name: str,
        tags: list[str],
        authorId: int,
        bookId: int = None,
        numViews: int = 0,
        averageRating: float = 0.0,
        ranking: int = 0,
    ):
        self.bookId = bookId
        self.name = name
        self.tags = tags
        self.authorId = authorId
        self.numViews = numViews
        self.averageRating = averageRating
        self.ranking = ranking

    @classmethod
    def fromRow(cls, bookRow):
        if not bookRow:
            return None
        return cls(
            bookId=bookRow[0],
            name=bookRow[1],
            tags=json.loads(bookRow[2]) if bookRow[2] is not None else [], 
            # have to convert raw json to a list for iteration in the template later
            authorId=bookRow[3],
            numViews=bookRow[4],
            averageRating=bookRow[5],
            ranking=bookRow[6],
        )

    @classmethod
    def retrieveBookDetails(cls, bookId: int):
        conn = None
        cursor = None
        try:
            conn = getDbConnection()
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM books WHERE Book_ID = ?", (bookId,))
            bookRow = cursor.fetchone()
            return cls.fromRow(bookRow), None
        except mariadb.Error as e:
            print(f"Database error retrieving book {bookId}: {e}")
            return None, e
        except Exception as e:
            print(f"Error retrieving book {bookId}: {e}")
            return None, e
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    @classmethod
    def retrieveOPF(cls, inputType: str, bookId: int = None, path: str = None):
        mode = (inputType or "").upper()
        try:
            if mode == "I":
                if bookId is None:
                    raise ValueError("No book id given. Did you mean 'p'?")
                path = os.path.join("books", str(bookId))
            elif mode == "P":
                if not path:
                    raise ValueError("No path given. Did you mean 'i'?")
            else:
                raise ValueError("Unrecognised input type. Use 'i' for id or 'p' for path.")
            #validates input to function
            containerPath = os.path.join(path, "META-INF", "container.xml")
            if not os.path.exists(containerPath):
                return None, BadEpubError(f"No container.xml found at {containerPath}")

            with open(containerPath, "r", encoding="utf-8") as f:
                containerXml = f.read()

            if not containerXml:
                return None, BadEpubError(f"Empty container.xml at {containerPath}")
            #finds container.xml which states where the rootfile is
            containerTree = ET.fromstring(containerXml)
            rootfile = None
            for elem in containerTree.iter():
                if "full-path" in elem.attrib:
                    rootfile = elem.attrib["full-path"]
                    break

            if not rootfile:
                return None, BadEpubError("No rootfile found in container.xml")
            #scans container to find opf location
            opfPath = os.path.join(path, *rootfile.split("/"))
            with open(opfPath, "r", encoding="utf-8") as f:
                opfXml = f.read()
             #returns opf contents
            return ET.fromstring(opfXml), None
        except Exception as e:
            print(f"Error retrieving OPF: {e}")
            return None, e

    @classmethod
    def retrieveChapters(cls, path: str):
        opfContents, err = cls.retrieveOPF("p", path=path)
        if err:
            return None, err

        manifestItems = {}
        spineIdRefs = []
        #iterates through the spine: basically a contents page, to get the order of the assets
        for elem in opfContents.iter():
            tagName = elem.tag.split("}")[-1]
            if tagName == "item" and "id" in elem.attrib and "href" in elem.attrib: 
                manifestItems[elem.attrib["id"]] = elem.attrib["href"] # finds the corresponding assets
            elif tagName == "itemref" and "idref" in elem.attrib:
                spineIdRefs.append(elem.attrib["idref"])

        chapters = [manifestItems[ref] for ref in spineIdRefs if ref in manifestItems] # creates a python array from retrieved assets
        return chapters, None

    @staticmethod
    def validateTagWeights(rawTags):
        if isinstance(rawTags, dict):
            parsed = rawTags
        elif isinstance(rawTags, str) and rawTags.strip():
            try:
                parsed = json.loads(rawTags)
            except json.JSONDecodeError as e:
                err = ValidationError(f"Invalid JSON for tags: {e}")
                print(err)
                return None, err
        else:
            err = ValidationError('Tags must be a JSON object like \'{"fantasy": 0.9}\'.')
            print(err)
            return None, err

        if not isinstance(parsed, dict) or not parsed:
            err = ValidationError('Tags must be non empty and aslo be json FOR EXAMPLE \'{"fantasy": 0.9}\'.')
            print(err)
            return None, err

        cleaned = {}
        for key, val in parsed.items():
            if not isinstance(key, str) or not key.strip():
                err = ValidationError("Tag keys must be non-empty strings.")
                print(err)
                return None, err
            if isinstance(val, bool) or not isinstance(val, (int, float)):
                err = ValidationError(f"Tag score for '{key}' must be a number between 0 and 1.")
                print(err)
                return None, err
            score = float(val)
            if score < 0.0 or score > 1.0:
                err = ValidationError(
                    f"Tag score for '{key}' must be between 0 and 1 (got {score})."
                )
                print(err)
                return None, err
            cleaned[key.strip()] = score

        return cleaned, None

    def upload(self):
        conn = None
        cursor = None
        try:
            conn = getDbConnection()
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO books (Name, Tags, Author_ID) VALUES (?, ?, ?)",
                (self.name, self.tags, self.authorId),
            )
            conn.commit()
            self.bookId = cursor.lastrowid
            return self.bookId, None
        except mariadb.Error as e:
            if conn:
                conn.rollback()
            print(f"Database error uploading book: {e}")
            return None, e
        except Exception as e:
            if conn:
                conn.rollback()
            print(f"Error uploading book: {e}")
            return None, e
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    @classmethod
    def uploadFromInfo(cls, name: str, authorId: int, tags: dict[str, float] | str):
        cleanedTags, err = cls.validateTagWeights(tags)
        if err:
            return None, err

        newBook = cls(name=name, tags=json.dumps(cleanedTags), authorId=authorId)
        return newBook.upload()


class shelf:
    def __init__(
        self,
        userId: int,
        shelfRow: int = 1,
        shelfId: int = None,
        bookIds: list[int] = None,
    ):
        self.shelfId = shelfId
        self.userId = userId
        self.shelfRow = shelfRow
        self.bookIds = list(bookIds) if bookIds is not None else []

    @classmethod
    def fromRow(cls, rowData, bookIds: list[int] = None):
        if not rowData:
            return None
        return cls(
            shelfId=rowData[0],
            shelfRow=rowData[1],
            userId=rowData[2],
            bookIds=bookIds,
        )

    @classmethod
    def retrieveUserShelves(cls, userId: int):
        conn = None
        cursor = None
        try:
            conn = getDbConnection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT Shelf_ID, ShelfRow, User_ID FROM shelves WHERE User_ID = ? ORDER BY ShelfRow ASC, Shelf_ID ASC",
                (userId,),
            )
            shelfRows = cursor.fetchall()
            shelvesList = []

            for shelfRow in shelfRows:
                shelfId = shelfRow[0]
                cursor.execute(
                    "SELECT Book_ID FROM shelfBook WHERE Shelf_ID = ? ORDER BY ShelfIndex ASC",
                    (shelfId,),
                )
                bookIds = [r[0] for r in cursor.fetchall()]
                shelvesList.append(cls.fromRow(shelfRow, bookIds=bookIds))

            return shelvesList, None
        except mariadb.Error as e:
            print(f"Database error retrieving shelves for user {userId}: {e}")
            return None, e
        except Exception as e:
            print(f"Error retrieving shelves for user {userId}: {e}")
            return None, e
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def create(self):
        conn = None
        cursor = None
        try:
            conn = getDbConnection()
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO shelves (ShelfRow, User_ID) VALUES (?, ?)",
                (self.shelfRow, self.userId),
            )
            conn.commit()
            self.shelfId = cursor.lastrowid
            return self, None
        except mariadb.Error as e:
            if conn:
                conn.rollback()
            print(f"Database error creating shelf: {e}")
            return None, e
        except Exception as e:
            if conn:
                conn.rollback()
            print(f"Error creating shelf: {e}")
            return None, e
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    def addBook(self, bookId: int, index: int = None):
        if bookId in self.bookIds:
            self.bookIds.remove(bookId)
        if index is None or index < 0 or index > len(self.bookIds):
            self.bookIds.append(bookId)
        else:
            self.bookIds.insert(index, bookId)
        return self.saveOrder()

    def removeBook(self, bookId: int):
        if bookId in self.bookIds:
            print(f"removing {bookId} from {self.bookIds}")
            self.bookIds.remove(bookId)
        return self.saveOrder()

    def saveOrder(self):
        if not self.shelfId:
            return None, ValueError("Shelf must be created with a shelfId before saving book order.")

        conn = None
        cursor = None
        try:
            print(f"shelf order is {self.bookIds}")
            conn = getDbConnection()
            cursor = conn.cursor()
            cursor.execute("DELETE FROM shelfBook WHERE Shelf_ID = ?", (self.shelfId,))
            for idx, bookId in enumerate(self.bookIds):
                cursor.execute(
                    "INSERT INTO shelfBook (Shelf_ID, Book_ID, ShelfIndex) VALUES (?, ?, ?)",
                    (self.shelfId, bookId, idx),
                )
            conn.commit()
            return self.bookIds, None
        except mariadb.Error as e:
            if conn:
                conn.rollback()
            print(f"Database error saving shelf order for shelf {self.shelfId}: {e}")
            return None, e
        except Exception as e:
            if conn:
                conn.rollback()
            print(f"Error saving shelf order for shelf {self.shelfId}: {e}")
            return None, e
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()



class recommendationEngine:
    def __init__(self, allTags: list[str] = None):
        self.allTags = list(allTags) if allTags is not None else []

    def buildVector(
        self,
        weights: dict[str, float] | str = None,
        tagOrder: list[str] = None,
        defaultScore: float = 0.0,
        allowEmpty: bool = False,
    ):
        if weights is None or (allowEmpty and isinstance(weights, dict) and not weights):
            parsed = {}
        else:
            parsed, err = book.validateTagWeights(weights)
            if err:
                return None, err

        keys = self._resolveTagKeys(tagOrder, [parsed])
        vec = [float(parsed.get(tag, defaultScore)) for tag in keys]
        return vec, None

    def buildUserVector(self, preferences: dict[str, float] | str = None, tagOrder: list[str] = None):
        return self.buildVector(
            weights=preferences,
            tagOrder=tagOrder,
            defaultScore=1.0,
            allowEmpty=True,
        )

    def buildBookVector(self, bookTags: dict[str, float] | str, tagOrder: list[str] = None):
        return self.buildVector(
            weights=bookTags,
            tagOrder=tagOrder,
            defaultScore=0.0,
            allowEmpty=False,
        )

    def scoreBook(self, bookObj, userPreferences: dict[str, float] | str = None):
        rawBookTags = getattr(bookObj, "tags", None)
        bookWeights, err = book.validateTagWeights(rawBookTags)
        if err:
            return None, err

        userWeights = {}
        if userPreferences:
            userWeights, err = book.validateTagWeights(userPreferences)
            if err:
                return None, err

        keys = self._resolveTagKeys(None, [userWeights, bookWeights])
        userVec, err = self.buildUserVector(userWeights, tagOrder=keys)
        if err:
            return None, err

        bookVec, err = self.buildBookVector(bookWeights, tagOrder=keys)
        if err:
            return None, err

        return self.cosineSimilarity(userVec, bookVec), None

    def recommendBooks(
        self,
        booksList: list,
        userPreferences: dict[str, float] | str = None,
        limit: int = None,
    ):
        scored = []
        for bookObj in booksList:
            similarity, err = self.scoreBook(bookObj, userPreferences=userPreferences)
            if err:
                return None, err

            ranking = getattr(bookObj, "ranking", 0) or 0
            numViews = getattr(bookObj, "numViews", 0) or 0
            averageRating = float(getattr(bookObj, "averageRating", 0.0) or 0.0)

            sortKey = (
                -round(similarity, 6),
                ranking if ranking > 0 else float("inf"),
                -numViews,
                -averageRating,
            )
            scored.append((sortKey, bookObj, similarity))

        scored.sort(key=lambda item: item[0])
        results = [(item[1], item[2]) for item in scored]
        return (results[:limit] if limit is not None else results), None

    def _resolveTagKeys(self, tagOrder: list[str] = None, sources: list[dict] = None):
        if tagOrder is not None:
            return list(tagOrder)
        if self.allTags:
            return list(self.allTags)

        seen = []
        for source in (sources or []):
            if isinstance(source, dict):
                for tag in source.keys():
                    if tag not in seen:
                        seen.append(tag)
        return seen

    @staticmethod
    def cosineSimilarity(vecA: list[float], vecB: list[float]) -> float:
        if not vecA or not vecB or len(vecA) != len(vecB):
            return 0.0

        dotProduct = sum(a * b for a, b in zip(vecA, vecB))
        magA = math.sqrt(sum(a * a for a in vecA))
        magB = math.sqrt(sum(b * b for b in vecB))

        if magA == 0.0 or magB == 0.0:
            return 0.0

        score = dotProduct / (magA * magB)
        return max(0.0, min(1.0, score))

#cleans epubs that are uploaded:

def rewriteChapterAssets(chapterHtml: str, chapterRelPath: str, bookId: int) -> str:
    soup = BeautifulSoup(chapterHtml, "html.parser")
    chapterDir = posixpath.dirname(chapterRelPath.replace("\\", "/"))

    for tag in soup.find_all(["img", "source", "link"]):
        attr = "href" if tag.name == "link" else "src"
        val = tag.get(attr)
        if not val or val.startswith(("http://", "https://", "data:", "#")):
            continue

        basePrefix = f"{chapterDir}/" if chapterDir else ""
        resolvedRelPath = posixpath.normpath(posixpath.join(basePrefix, val))
        if resolvedRelPath.startswith(".."):
            continue

        tag[attr] = f"/book/{bookId}/{resolvedRelPath}"

    return str(soup)


@app.route("/")
def index():
    #general home page that new users should see first
    #should be index.html
    return render_template( "index.html" )
@app.route("/about")
def about():
    #something something goals of this project, support me on kofi
    return render_template("about.html")

@app.route("/discover")
def discover():
    signedIn = "user_id" in session
    conn = None
    cursor = None
    try:
        conn = getDbConnection()
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM books;")
        bookRows = cursor.fetchall()
        booksWithAuthors = []

        for bookRow in bookRows:
            bookObj = book.fromRow(bookRow)
            authorObj, err = user.retrieveUserDetails("i", userId=bookObj.authorId)
            if err and not isinstance(err, UserNotFoundError):
                print(f"Error loading author {bookObj.authorId}: {err}")
            authorName = authorObj.username if authorObj else "Unknown"
            booksWithAuthors.append((bookObj, authorName))

        return render_template("discover.html", bookInfo=booksWithAuthors, signedIn=signedIn)
    except mariadb.Error as e:
        print(f"Database error loading discover: {e}")
        return "Something went wrong loading the page. Please try again later.", 500
    except Exception as e:
        print(f"Error loading discover: {e}")
        return "Something went wrong loading the page. Please try again later.", 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


#log in stuff:

@app.route("/profile")
def profile():
    if "user_id" not in session:
        return redirect(url_for("authPage"))

    userDetails, err = user.retrieveUserDetails( inputType="i", userId=session["user_id"])
    if err:
        print(f"Possible erroneous user_id in session. ERROR type: {type(err)}")
        print(err)
        return redirect(url_for("signOut"))
    userShelves, err = shelf.retrieveUserShelves(userId=session["user_id"])
    if err:
        print(f"Error retrieving shelves??: {err}")
        books = None
    else:
        shelves = userShelves
        books = {} # a dictionary so the book object can be referred to from its id
        for shelfObj in shelves:
            for bookId in shelfObj.bookIds:
                bookObj, err = book.retrieveBookDetails(bookId)
                if err:
                    print(f"Error retrieving book from shelf data: {err}")
                else:
                    books[bookId] = bookObj
    return render_template("profile.html", user=userDetails, shelves=shelves, books=books)


@app.route("/auth")
@app.route("/auth/")
@app.route("/auth/<message>")
def authPage(message=None):
    if "user_id" not in session:
        return render_template("auth.html", message=message)
    return redirect(url_for("index"))


@app.route("/login_verify", methods=["POST"])
def logIn():
    usernameInput = request.form.get("username")
    passwordInput = request.form.get("password")
    if not usernameInput or not passwordInput:
        return redirect(url_for("authPage", message=f"{usernameInput}, {passwordInput} no username or no password given?"))

    userDetails, err = user.retrieveUserDetails("n", username=usernameInput)
    if err and not isinstance(err, UserNotFoundError):
        print(err)
        return redirect(url_for("authPage", message="We had an error, please try again"))
    if userDetails and check_password_hash(userDetails.hashedPassword, passwordInput):
        session["user_id"] = userDetails.userId
        return redirect(url_for("index"))

    return redirect(url_for("authPage", message="Incorrect username or password"))



@app.route("/signup_verify", methods=["POST"])
def signUp():
    email = request.form.get("registerEmail")
    usernameInput = request.form.get("username")
    passwordInput = request.form.get("password")
    isAuthorInput = request.form.get("isiAuthor")

    strength = user.passwordStrength(passwordInput)
    if strength < 1:
        return redirect(
            url_for(
                "authPage",
                message=f"Password strength is only {int(strength)}: not strong enough",
            )
        )

    hashedPassword = generate_password_hash(passwordInput)
    if not isAuthorInput:
        newUser = user(username=usernameInput, hashedPassword=hashedPassword, email=email)
    else:
        newUser = author(username=usernameInput, hashedPassword=hashedPassword, email=email)

    _, err = newUser.upload()
    if err:
        if isinstance(err, EmailAlreadyExistsError):
            return render_template("auth.html", message=f"Error signing up: {err}")
        return render_template("auth.html", message="Could not complete sign up. Please try again.")

    return render_template("auth.html")

@app.route("/auth")
def auth():
    
    return render_template( "auth.html", message=message )


@app.route("/signout")
def signOut():
    session.pop("user_id", None)
    return redirect(url_for("authPage"))


@app.route("/forgot_password")
def forgotPassword():
    pass




@app.route("/upload_book", methods=["GET", "POST"])
def upload_book():
    if request.method == "GET":
        return render_template("book_upload.html")

    if "user_id" not in session:
        return "401, make an author account lil man. then you can upload your own books :)", 401

    epubFile = request.files.get("epub_file")
    name = request.form.get("name", "").strip()
    rawTags = request.form.get("tags", "").strip()

    if not epubFile or not name:
        return "Book name and EPUB file are required.", 400

    cleanedTags, err = book.validateTagWeights(rawTags)
    if err:
        return str(err), 400

    currentUser, err = user.retrieveUserDetails("i", userId=session["user_id"])
    if err:
        return "Could not verify account. Please try again.", 500
    if not currentUser or not currentUser.isAuthor:
        return (
            "you're not an author lil man. make an author account to start making your own books :)",
            401,
        )

    bookId, err = book.uploadFromInfo(name=name, authorId=currentUser.userId, tags=cleanedTags)
    if err:
        return "Could not upload book. Please try again.", 500

    extractPath = os.path.join("books", str(bookId))
    os.makedirs(extractPath, exist_ok=True)
    tempEpubPath = os.path.join(extractPath, "upload.epub")
    epubFile.save(tempEpubPath)

    with zipfile.ZipFile(tempEpubPath, "r") as zipRef:
        zipRef.extractall(extractPath)

    os.remove(tempEpubPath)

    chapters, err = book.retrieveChapters(extractPath)
    if err:
        return str(err), 400

    return redirect(f"/book/{bookId}")


@app.route("/book/<int:book_id>/read/")
@app.route("/book/<int:book_id>/read/<int:chapter_index>")
@app.route("/book/<int:book_id>/read/<path:chapter_path>")
def readBook(book_id, chapter_path=None, chapter_index=0):
    bookObj, err = book.retrieveBookDetails(book_id)
    if err:
        return "Something went wrong loading this book. Please try again later.", 500
    if not bookObj:
        return "book not in database?", 404

    bookDir = os.path.join("books", str(book_id))
    if not os.path.exists(bookDir):
        return f"<h3>404 epub file not found!</h3><p>cant find epub at <b>{bookDir}</b></p>", 404

    chapters, err = book.retrieveChapters(bookDir)
    if err:
        if isinstance(err, BadEpubError): 
  # uses custom error (!) and also handles the error of a malformed epub file being in the system well.
 # I will automatically report every issue once that system is working"
            print(f"bad EPUB for book {book_id}: {err}")
            return "This EPUB file appears to be invalid or corrupted.", 422
        print(f"cant retrieve book id {book_id}: {err}")
        return "Error retrieving chapters", 404

    if not chapters:
        return "No chapters found in EPUB.", 404

    chapter_index = max(0, min(len(chapters) - 1, chapter_index))

    if chapter_path:
        if not chapter_path.endswith((".html", ".xhtml", ".htm")):
            return redirect(url_for("asset", book_id=book_id, path=chapter_path))
        matches = [ch for ch in chapters if chapter_path in ch]
        if matches:
            chapter_index = chapters.index(matches[0])
        else:
            return f'chapter, "{chapter_path}" not found in chapters : \n{chapters}', 404

    chapterRelPath = chapters[chapter_index]
    fullChapterPath = os.path.join(bookDir, *chapterRelPath.split("/"))
    with open(fullChapterPath, "r", encoding="utf-8") as b:
        chapterHtml = rewriteChapterAssets(b.read(), chapterRelPath, book_id)
    #cleans the asset references before passing it on B-D
    return render_template(
        "reader.html",
        book=bookObj,
        chapters=chapters,
        current_chapter=chapterHtml,
        current_index=chapter_index,
    )


@app.route("/book/<int:book_id>")
def bookDetail(book_id):
    bookObj, err = book.retrieveBookDetails(book_id)
    if err:
        return "Something went wrong loading this book. Please try again later.", 500
    if not bookObj:
        abort(404, description="404 book not found :O")

    authorObj, authorErr = user.retrieveUserDetails("i", userId=bookObj.authorId)
    if authorErr and not isinstance(authorErr, UserNotFoundError):
        print(f"Error loading author {bookObj.authorId} for book {book_id}: {authorErr}")
    authorName = authorObj.username if authorObj and authorObj.isAuthor else None
    inLibrary = False
    if 'user_id' in session:
        userShelves, err = shelf.retrieveUserShelves(session['user_id'])
        if err:
            print(f"Error retrieving user shelves: {err}")
        else:
            for shelfObj in userShelves:
                print(shelfObj.bookIds)
                print(book_id)
                if int(book_id) in shelfObj.bookIds:
                    inLibrary = True
                    break
    return render_template("bookDetail.html", book=bookObj, author=authorName, inLibrary=inLibrary)


@app.route("/add_to_lib/<int:book_id>", methods=["POST"])
def toggleLibraryBook(book_id):
    if 'user_id' not in session:
        return redirect( url_for( "authPage" , message="Make an account to save things to your library") )
    userId = session['user_id']
    shelves, err = shelf.retrieveUserShelves(userId) 
    if err:
        print(f"error retrieving shelf data: {err}")
        return redirect( url_for( 'bookDetail', book_id=book_id) )
    if len(shelves) == 0:
        shelfObj = shelf(userId=userId, bookIds=[book_id] )
        shelfObj.create() 
        return redirect( url_for( 'bookDetail', book_id=book_id ) )
    print(f"removing bookId {book_id}")
    for shelfObj in shelves:
        if int(book_id) in shelfObj.bookIds:
            shelfObj.removeBook(bookId=book_id)
            return redirect( url_for( 'bookDetail' , book_id=book_id) )
    shelves[0].addBook(book_id, index=0) # if not there, then it actually adds it
    return redirect( url_for( 'bookDetail', book_id=book_id ) )

            
            

@app.route("/book/<int:book_id>/cover")
def cover(book_id):
    extractPath = os.path.join("books", str(book_id))
    opfContents, err = book.retrieveOPF("p", path=extractPath)
    if err:
        if isinstance(err, BadEpubError):
            print(f"bad EPUB cover for book {book_id}: {err}")
            return "Could not read cover from EPUB.", 422
        print(err)
        return "Error retrieving cover", 404

    for tag in opfContents.iter():
        if tag.tag.endswith("item") and tag.attrib.get("id") == "cover" and "href" in tag.attrib:
            coverHref = posixpath.normpath(tag.attrib["href"].replace("\\", "/"))
            if not coverHref.startswith(".."):
                return redirect(f"/book/{book_id}/{coverHref}")

    return "Cover not found", 404


@app.route("/book/<int:book_id>/<path:path>")
def asset(book_id, path): 
    #checks that the file is within this functions' jurisdiction, else forwards it to asset... or at least it should? figure this out future me
    if path.endswith((".html", ".xhtml", ".htm")):
        return redirect(url_for("readBook", book_id=book_id, chapter_path=path))

    bookRoot = os.path.realpath(os.path.join("books", str(book_id)))
    targetPath = os.path.realpath(os.path.join(bookRoot, *path.split("/")))

    if os.path.commonpath([bookRoot, targetPath]) != bookRoot:
        return "Access denied", 403
    if not os.path.exists(targetPath):
        return f'Asset at "{path}" not found :/', 404

    return send_file(targetPath)


if __name__ == "__main__":
    app.run()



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

