DROP TABLE IF EXISTS Attempts;
DROP TABLE IF EXISTS Routes;
DROP TABLE IF EXISTS Colours;
DROP TABLE IF EXISTS Locations;
DROP TABLE IF EXISTS Gyms;
DROP TABLE IF EXISTS Companys;
DROP TABLE IF EXISTS Grades;
DROP TABLE IF EXISTS GradeSystems;
DROP TABLE IF EXISTS Climbers;
DROP TABLE IF EXISTS PrivacyPrefs;
DROP TABLE IF EXISTS Type_table;
DROP TABLE IF EXISTS Modes;
DROP TABLE IF EXISTS Access_table;
DROP TABLE IF EXISTS Results;

-- Create GradeSystem table
CREATE TABLE GradeSystems (
	GradingSystem VARCHAR(50) PRIMARY KEY
);

-- Create Grade table
CREATE TABLE Grades (
    GradingSystem VARCHAR(50),
    Grade VARCHAR(50),
    GradeOrder INT,
    PRIMARY KEY (GradingSystem, Grade),
	FOREIGN KEY (GradingSystem) REFERENCES GradeSystems (GradingSystem)
);

-- Create Company table
CREATE TABLE Companys (
    CompanyName VARCHAR(50) PRIMARY KEY,
    BoulderGradeSystem VARCHAR(50),
    SportGradeSystem VARCHAR(50),
    PrimaryCountry VARCHAR(50),
    FOREIGN KEY (BoulderGradeSystem) REFERENCES GradeSystems (GradingSystem),
    FOREIGN KEY (SportGradeSystem) REFERENCES GradeSystems (GradingSystem)
);

-- Create Gym table
CREATE TABLE Gyms (
    CompanyName VARCHAR(50),
    Suburb VARCHAR(50),
    City VARCHAR(50),
    Country VARCHAR(50),
    PRIMARY KEY (CompanyName, Suburb),
    FOREIGN KEY (CompanyName) REFERENCES Companys (CompanyName)
);

-- Create Climber table
CREATE TABLE Climbers (
    Username VARCHAR(50) PRIMARY KEY,
    Pass VARCHAR(500),
    FirstName VARCHAR(50),
    LastName VARCHAR(50),
    PrivacyPref VARCHAR(50) DEFAULT 'Alias',
    Access VARCHAR(50),
    Email VARCHAR(50),
    Phone VARCHAR(50),
    Photo VARBINARY(MAX),
    FB VARCHAR(50),
    Insta VARCHAR(50),
    YT VARCHAR(50),
    X VARCHAR(50)
);

-- Create Access table
CREATE TABLE Access_table ( Access VARCHAR(50) PRIMARY KEY );

-- Create Location table
CREATE TABLE Locations (
    CompanyName VARCHAR(50),
    Suburb VARCHAR(50),
    Location VARCHAR(50),
    Area VARCHAR(50) Default 'sport',
    PRIMARY KEY (CompanyName, Suburb, Location),
    FOREIGN KEY (CompanyName, Suburb) REFERENCES Gyms (CompanyName, Suburb)
);

-- Create Type table
CREATE TABLE Type_table ( Type_column VARCHAR(50) PRIMARY KEY );

-- Create Mode table
CREATE TABLE Modes ( Mode_column VARCHAR(50) PRIMARY KEY );

-- Create PrivacyPref table
CREATE TABLE PrivacyPrefs (
    PrivacyPref VARCHAR(50) PRIMARY KEY
);

-- Create Result table with ResultOrder column
CREATE TABLE Results (
    Result VARCHAR(50) PRIMARY KEY,
    ResultOrder INT, 
    );

-- Create Colour table
CREATE TABLE Colours (
    CompanyName VARCHAR(50),
    Colour VARCHAR(50),
    PRIMARY KEY (CompanyName, Colour),
    FOREIGN KEY (CompanyName) REFERENCES Companys (CompanyName)
);

-- Create Route table
CREATE TABLE Routes (
    RID INT IDENTITY(1,1) PRIMARY KEY,
    CreationDate DATE,
    CompanyName VARCHAR(50),
    Suburb VARCHAR(50),
    Location VARCHAR(50),
    GradingSystem VARCHAR(50),
    Grade VARCHAR(50),
    Type_column VARCHAR(50),
    Colour VARCHAR(50),
    NumberHolds INTEGER DEFAULT 0,
    Existing INTEGER,
    FOREIGN KEY (CompanyName, Suburb) REFERENCES Gyms (CompanyName, Suburb),
    FOREIGN KEY (GradingSystem, Grade) REFERENCES Grades (GradingSystem, Grade),
    FOREIGN KEY (CompanyName, Suburb, Location) REFERENCES Locations (CompanyName, Suburb, Location),
    FOREIGN KEY (Type_column) REFERENCES Type_table (Type_column),
    FOREIGN KEY (CompanyName, Colour) REFERENCES Colours (CompanyName, Colour)
);

-- Create Attempt table
CREATE TABLE Attempts (
    Username VARCHAR(50),
    RID INTEGER,
    Mode_column VARCHAR(50),
    AttemptNo INTEGER,
    Date_column DATE,
    Time_column TIME,
    Result VARCHAR(50),
    Rating INT DEFAULT 0,
    Notes VARCHAR(500),
    Video VARBINARY(MAX),
    PRIMARY KEY (
        Username,
        RID,
        Mode_column,
        AttemptNo
    ),
    FOREIGN KEY (Username) REFERENCES Climbers (Username),
    FOREIGN KEY (RID) REFERENCES Routes (RID),
    FOREIGN KEY (Mode_column) REFERENCES Modes (Mode_column)
);