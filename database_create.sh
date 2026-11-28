mariadb --password=mariadb --execute="
create database NEA;

use NEA;

grant all privileges *.* to 'rcm4yo'@'localhost';

CREATE TABLE user (
    User_ID INT AUTO_INCREMENT NOT NULL PRIMARY KEY,
    Username VARCHAR(255) NOT NULL UNIQUE,
    Ranking INT DEFAULT 0,
    Email VARCHAR(255) NOT NULL UNIQUE,
    IsAuthor BOOLEAN DEFAULT FALSE,
    password_salt VARCHAR(255) NOT NULL,
    tags JSON,
    hashed_password VARCHAR(255) NOT NULL
);

CREATE TABLE books (
    Book_ID INT AUTO_INCREMENT NOT NULL PRIMARY KEY,
    Name VARCHAR(255) NOT NULL,
    Tags JSON,
    Author_ID INT NOT NULL,
    NumViews INT DEFAULT 0,
    AverageRating DEC(3,2) DEFAULT 2.50,
    Ranking INT DEFAULT 0,
    FOREIGN KEY (Author_ID) REFERENCES user(User_ID) ON DELETE CASCADE
);

CREATE TABLE reviews (
    Review_ID INT AUTO_INCREMENT NOT NULL PRIMARY KEY,
    Rating INT NOT NULL CHECK (Rating BETWEEN 1 AND 5),
    Description TEXT,
    Contains_Spoilers BOOLEAN DEFAULT FALSE,
    Reader_ID INT NOT NULL,
    Book_ID INT NOT NULL,
    FOREIGN KEY (Reader_ID) REFERENCES user(User_ID) ON DELETE CASCADE,
    FOREIGN KEY (Book_ID) REFERENCES books(Book_ID) ON DELETE CASCADE
);
CREATE TABLE comments (
    Comment_ID INT AUTO_INCREMENT NOT NULL PRIMARY KEY,
    ParentComment_ID INT NULL,
    Content TEXT,
    UserID INT NOT NULL,
    BookID INT NOT NULL,
    ContainsSpoiler BOOLEAN DEFAULT FALSE,
    Chapter INT,
    FOREIGN KEY (ParentComment_ID) REFERENCES comments(Comment_ID) ON DELETE SET NULL,
    FOREIGN KEY (UserID) REFERENCES user(User_ID) ON DELETE CASCADE,
    FOREIGN KEY (BookID) REFERENCES books(Book_ID) ON DELETE CASCADE
);

CREATE TABLE booksProgress (
    User_ID INT NOT NULL,
    Book_ID INT NOT NULL,
    BookPage INT DEFAULT 1,
    LastSynced TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    ScrollPercent DECIMAL(5,2) DEFAULT 0.00,
    PRIMARY KEY (User_ID, Book_ID),
    FOREIGN KEY (User_ID) REFERENCES user(User_ID) ON DELETE CASCADE,
    FOREIGN KEY (Book_ID) REFERENCES books(Book_ID) ON DELETE CASCADE
);
CREATE TABLE settings (
    Setting_ID INT AUTO_INCREMENT NOT NULL PRIMARY KEY,
    Setting VARCHAR(32)
);
CREATE TABLE userSettings(
    User_ID INT NOT NULL,
    Setting_ID INT NOT NULL,
    Type BOOL DEFAULT TRUE,
    value_int INT NULL,
    value_str VARCHAR(255) NULL,
    PRIMARY KEY (User_ID, Setting_ID),
    FOREIGN KEY (User_ID) REFERENCES user(User_ID) ON DELETE CASCADE,
    FOREIGN KEY (Setting_ID) REFERENCES settings(Setting_ID) ON DELETE CASCADE
);
CREATE TABLE bookChapter (
    Book_ID INT NOT NULL,
    BookChapter INT DEFAULT 1,
    Text LONGTEXT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
    PRIMARY KEY (Book_ID, BookChapter),
    FOREIGN KEY (Book_ID) REFERENCES books(Book_ID) ON DELETE CASCADE
);
"

