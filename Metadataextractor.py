"""***************************************************************************
 *
 *                            metadataextractor.py
 *
 * Project Name:        Aegean Archive
 *       Module:        Metadata Import + Database Storage
 *        Autor:        Angelos Daroukakis
 *         Date:        2026-02-16
 *  Last Update:        2026-02-16
 *      Version:        8.1.0
 *
 *      Summary:
 * This program imports image files, extracts metadata (EXIF + GPS),
 * and stores everything into a MariaDB database.
 *
 ***************************************************************************
"""

# ============================================================
# IMPORTS
# ============================================================

# Path helps us handle file paths like:
from pathlib import Path

# Tkinter is used to open file selection windows
from tkinter import Tk, filedialog, messagebox

# mysql.connector lets Python communicate with MariaDB/MySQL
import mysql.connector

# Pillow is used to open images and read metadata
from PIL import Image

from PIL.ExifTags import TAGS, GPSTAGS


# ============================================================
# CONFIGURATION
# ============================================================

# Name of the database where images will be stored
DB_NAME = "photo_archive"

# Folder where imported images will be copied to
IMAGE_STORAGE_FOLDER = Path("photo_archive")

# Allowed file formats for import
SUPPORTED_IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png",
    ".bmp", ".gif"
}

# EXIF metadata uses numbers internally.
# This dictionary maps names like "Make" → numeric ID
TAG_NAME_TO_ID = {name: tag_id for tag_id, name in TAGS.items()}

# EXIF sub-block for camera settings
EXIF_IFD_TAG = 0x8769

# EXIF sub-block for GPS data
GPS_IFD_TAG = 0x8825


# ============================================================
# SQL SAFE CONVERTER
# ============================================================

def sql_safe(value):
    """
    Converts any EXIF/Pillow datatype into something MariaDB can store.

    MariaDB only supports:
    - int (whole number)
    - float (decimal number)
    - str (text)
    - None (empty)
    """

    # If value is empty, return None
    if value is None:
        return None

    # If value is already safe, return directly
    if isinstance(value, (int, float, str)):
        return value

    # EXIF often stores fractions like 1/250
    # These have numerator and denominator
    if hasattr(value, "numerator") and hasattr(value, "denominator"):
        try:
            # Convert fraction into decimal
            return float(value.numerator) / float(value.denominator)
        except Exception:
            # If conversion fails, return None
            return None

    # If the value is a list or tuple, convert into string
    if isinstance(value, (tuple, list)):
        return str(value)

    # Default: convert everything else into text
    return str(value)


# ============================================================
# DATABASE CONNECTION
# ============================================================

def open_database():
    """
    Opens a connection to the MariaDB database.
    Think of it like "logging in" to the database.
    """

    return mysql.connector.connect(
        host="localhost",      # Database runs locally on this PC
        user="root",           # Username
        password="root",       # Password
        port=3306,             # Default MariaDB port
        database=DB_NAME       # Database name
    )


# ============================================================
# TABLE CREATION
# ============================================================

def create_tables():
    """
    Creates all necessary tables if they do not already exist.
    """

    # Open connection
    connection = open_database()

    # Cursor is used to send SQL commands
    cursor = connection.cursor()

    # ---------------------------
    # TABLE 1: images
    # ---------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS images (
            id INT AUTO_INCREMENT PRIMARY KEY,
            filename VARCHAR(255) NOT NULL,
            filepath VARCHAR(500) NOT NULL,
            filesize BIGINT NOT NULL,
            image_width INT NOT NULL,
            image_height INT NOT NULL,
            format VARCHAR(50) NOT NULL,
            mode VARCHAR(20) NOT NULL,
            animated BOOLEAN NOT NULL,
            frames INT NOT NULL,
            dpi_x FLOAT,
            dpi_y FLOAT,
            compression VARCHAR(50),
            icc_profile BOOLEAN NOT NULL
        )
    """)

    # ---------------------------
    # TABLE 2: photoexif
    # ---------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS photoexif (
            image_id INT PRIMARY KEY,
            camera_make VARCHAR(100),
            camera_model VARCHAR(100),
            lens_model VARCHAR(150),
            exposure_time FLOAT,
            aperture FLOAT,
            iso INT,
            focal_length FLOAT,
            focal_length_35mm INT,
            exposure_program INT,
            metering_mode INT,
            white_balance INT,
            flash INT,
            orientation INT,
            datetime_original VARCHAR(50),
            datetime_digitized VARCHAR(50),
            software VARCHAR(100),
            FOREIGN KEY (image_id)
                REFERENCES images(id)
                ON DELETE CASCADE
        )
    """)

    # ---------------------------
    # TABLE 3: gps
    # ---------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS gps (
            image_id INT PRIMARY KEY,
            latitude DOUBLE,
            longitude DOUBLE,
            altitude DOUBLE,
            latitude_ref CHAR(1),
            longitude_ref CHAR(1),
            altitude_ref TINYINT,
            FOREIGN KEY (image_id)
                REFERENCES images(id)
                ON DELETE CASCADE
        )
    """)

    # Save changes
    connection.commit()

    # Close everything
    cursor.close()
    connection.close()


# ============================================================
# EXIF EXTRACTION HELPERS
# ============================================================

def extract_full_exif(image: Image.Image) -> dict:
    """
    Reads EXIF metadata from an image.
    Also merges camera sub-block + GPS sub-block.
    """

    # Get raw EXIF data
    exif_data = image.getexif()

    # If image has no EXIF, return empty dict
    if not exif_data:
        return {}

    # Convert EXIF into normal Python dictionary
    merged = dict(exif_data)

    # Try reading camera EXIF sub-block
    try:
        exif_ifd = exif_data.get_ifd(EXIF_IFD_TAG)
        if isinstance(exif_ifd, dict):
            merged.update(exif_ifd)
    except Exception:
        pass

    # Try reading GPS EXIF sub-block
    try:
        gps_ifd = exif_data.get_ifd(GPS_IFD_TAG)
        if isinstance(gps_ifd, dict):
            merged[GPS_IFD_TAG] = gps_ifd
    except Exception:
        pass

    return merged


def get_exif_tag(exif: dict, tag_name: str):
    """
    Returns the EXIF value for a readable tag name.
    Example: "Make" → "Canon"
    """

    # Convert tag name into numeric EXIF ID
    tag_id = TAG_NAME_TO_ID.get(tag_name)

    # Return value if tag exists
    return exif.get(tag_id) if tag_id else None


# ============================================================
# GPS CONVERSION
# ============================================================

def coords_to_degrees(coord, reference):
    """
    Converts GPS coordinates from EXIF format into decimal degrees.

    EXIF format example:
    (46°, 30', 15")
    """

    # If there is no coordinate, return None
    if not coord:
        return None

    # Convert each part safely into float
    parts = [sql_safe(part) for part in coord]

    # GPS must have exactly 3 parts
    if len(parts) != 3:
        return None

    # Convert degrees/minutes/seconds into decimal number
    degrees = parts[0] + parts[1] / 60 + parts[2] / 3600

    # South and West coordinates must be negative
    if reference in ("S", "W"):
        return -degrees

    return degrees


# ============================================================
# IMAGE ARCHIVING
# ============================================================

def archive_image(path: Path) -> Path:
    """
    Copies an image into the archive folder.
    Returns the stored path.
    """

    # Create archive folder if missing
    IMAGE_STORAGE_FOLDER.mkdir(exist_ok=True)

    # Destination path inside archive folder
    stored_path = IMAGE_STORAGE_FOLDER / path.name

    # Only copy file if it does not already exist
    if not stored_path.exists():
        stored_path.write_bytes(path.read_bytes())

    return stored_path


# ============================================================
# DATABASE INSERTS
# ============================================================

def insert_image_record(cursor, stored_path: Path, image: Image.Image):
    """
    Inserts technical image data into the images table.
    Returns the new image_id.
    """

    # Read DPI info if available
    dpi = image.info.get("dpi")
    dpi_x = sql_safe(dpi[0]) if dpi else None
    dpi_y = sql_safe(dpi[1]) if dpi else None

    # Read compression type if available
    compression = sql_safe(image.info.get("compression"))

    # Check if ICC color profile exists
    icc_profile = bool(image.info.get("icc_profile"))

    # Check if image is animated (GIF)
    animated = getattr(image, "is_animated", False)
    frames = getattr(image, "n_frames", 1)

    # File size in bytes
    filesize = stored_path.stat().st_size

    # Insert into database
    cursor.execute("""
        INSERT INTO images (
            filename, filepath,
            filesize,
            image_width, image_height,
            format, mode,
            animated, frames,
            dpi_x, dpi_y,
            compression, icc_profile
        )
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """, (
        stored_path.name,
        str(stored_path),
        int(filesize),
        int(image.width),
        int(image.height),
        str(image.format),
        str(image.mode),
        bool(animated),
        int(frames),
        dpi_x,
        dpi_y,
        compression,
        icc_profile
    ))

    # Return ID of inserted image
    return cursor.lastrowid


def insert_exif_record(cursor, image_id: int, exif: dict):
    """
    Stores camera EXIF metadata into the photoexif table.
    """

    cursor.execute("""
        INSERT INTO photoexif (
            image_id,
            camera_make, camera_model, lens_model,
            exposure_time, aperture, iso,
            focal_length, focal_length_35mm,
            exposure_program, metering_mode,
            white_balance, flash, orientation,
            datetime_original, datetime_digitized,
            software
        )
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """, (
        image_id,
        sql_safe(get_exif_tag(exif, "Make")),
        sql_safe(get_exif_tag(exif, "Model")),
        sql_safe(get_exif_tag(exif, "LensModel")),
        sql_safe(get_exif_tag(exif, "ExposureTime")),
        sql_safe(get_exif_tag(exif, "FNumber")),
        sql_safe(get_exif_tag(exif, "ISOSpeedRatings")),
        sql_safe(get_exif_tag(exif, "FocalLength")),
        sql_safe(get_exif_tag(exif, "FocalLengthIn35mmFilm")),
        sql_safe(get_exif_tag(exif, "ExposureProgram")),
        sql_safe(get_exif_tag(exif, "MeteringMode")),
        sql_safe(get_exif_tag(exif, "WhiteBalance")),
        sql_safe(get_exif_tag(exif, "Flash")),
        sql_safe(get_exif_tag(exif, "Orientation")),
        sql_safe(get_exif_tag(exif, "DateTimeOriginal")),
        sql_safe(get_exif_tag(exif, "DateTimeDigitized")),
        sql_safe(get_exif_tag(exif, "Software"))
    ))


def insert_gps_record(cursor, image_id: int, exif: dict):
    """
    Stores GPS metadata into the gps table (only if present).
    """

    # Get GPS raw block
    gps_raw = exif.get(GPS_IFD_TAG)

    # If no GPS data exists, stop here
    if not isinstance(gps_raw, dict):
        return

    # Convert numeric GPS tags into readable names
    gps = {GPSTAGS.get(key, key): value for key, value in gps_raw.items()}

    # Get coordinate references (N/S/E/W)
    latitude_ref = gps.get("GPSLatitudeRef")
    longitude_ref = gps.get("GPSLongitudeRef")

    # Convert coordinates into decimal degrees
    latitude = coords_to_degrees(gps.get("GPSLatitude"), latitude_ref)
    longitude = coords_to_degrees(gps.get("GPSLongitude"), longitude_ref)

    # Get altitude if available
    altitude = sql_safe(gps.get("GPSAltitude"))
    altitude_ref = gps.get("GPSAltitudeRef")

    # Insert into gps table
    cursor.execute("""
        INSERT INTO gps (
            image_id,
            latitude, longitude, altitude,
            latitude_ref, longitude_ref, altitude_ref
        )
        VALUES (%s,%s,%s,%s,%s,%s,%s)
    """, (
        image_id,
        sql_safe(latitude),
        sql_safe(longitude),
        altitude,
        latitude_ref,
        longitude_ref,
        altitude_ref
    ))


# ============================================================
# FULL PIPELINE
# ============================================================

def store_image_and_metadata(path: Path):
    """
    Full process:
    1. Copy image into archive folder
    2. Extract EXIF + GPS metadata
    3. Insert image record
    4. Insert EXIF record
    5. Insert GPS record
    """

    # Copy image into archive folder
    stored_path = archive_image(path)

    # Open database connection
    connection = open_database()
    cursor = connection.cursor()

    # Open image file safely
    with Image.open(stored_path) as image:

        # Extract full EXIF dictionary
        exif = extract_full_exif(image)

        # Insert technical image data
        image_id = insert_image_record(cursor, stored_path, image)

        # Insert camera metadata
        insert_exif_record(cursor, image_id, exif)

        # Insert GPS metadata if available
        insert_gps_record(cursor, image_id, exif)

    # Save all inserts permanently
    connection.commit()

    # Close database connection
    cursor.close()
    connection.close()


# ============================================================
# FILE PICKER UI
# ============================================================

def pick_paths():
    """
    Opens a dialog where the user selects:
    - individual files
    OR
    - a folder to scan
    """

    # Create hidden tkinter window
    root = Tk()
    root.withdraw()

    # Ask user which mode to use
    if messagebox.askyesno(
        "Auswahl",
        "Einzelne Dateien auswählen?\nNein = ganzen Ordner scannen."
    ):

        # User selects multiple files
        files = filedialog.askopenfilenames(title="Bilder auswählen")

        # Convert file strings into Path objects
        paths = [Path(file) for file in files]

    else:
        # User selects a folder
        folder = filedialog.askdirectory(title="Ordner auswählen")

        # If no folder selected, return empty list
        if not folder:
            paths = []
        else:
            # Scan folder and keep only supported images
            paths = [
                path for path in Path(folder).iterdir()
                if path.is_file()
                and path.suffix.lower() in SUPPORTED_IMAGE_EXTENSIONS
            ]

    # Destroy tkinter window
    root.destroy()

    return paths


# ============================================================
# MAIN PROGRAM
# ============================================================

def main():
    """
    Main program entry point.
    """

    # Create tables if missing
    create_tables()

    # Let user select images
    paths = pick_paths()

    # If no images selected, stop program
    if not paths:
        print("Keine Bilder gefunden.")
        return

    # Print how many images will be stored
    print(f"{len(paths)} Speichervorgang beginnt.")

    # Loop through all selected images
    for path in paths:
        print(f"Gespeichert: {path.name}")

        # Store image + metadata
        store_image_and_metadata(path)

    # Finished message
    print("Speichervorgang beendet.")


# Run main only if script is executed directly
if __name__ == "__main__":
    main()
