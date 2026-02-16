# Aegean Archive

*Kleines Fotoarchiv zur Speicherung und Anzeige von Bildern mit Metadaten über eine MariaDB-Datenbank und ein Webinterface.*

## Überblick

Aegean Archive ist ein Projekt, das während des Sportferienprojekts entwickelt wurde, um persönliche Fotos strukturiert zu speichern und später schnell wiederzufinden. Die Idee entstand aus dem Problem, dass Bilder oft unsortiert an verschiedenen Orten liegen und die Suche nach bestimmten Erinnerungen viel Aufwand bedeutet.

Das System kombiniert einen Python-Metadatenleser mit einer MariaDB-Datenbank. Bilder werden in einem lokalen Archivordner gespeichert, während alle wichtigen Informationen wie EXIF-Daten, Kameraangaben und GPS optional in Tabellen abgelegt werden. Zusätzlich gibt es ein Webinterface mit Galerieansicht und Filterfunktionen nach Datum und Dateiname.

Aktuell ist das Projekt funktionsfähig und bildet eine solide Grundlage für spätere Erweiterungen.

## Installation

1. Repository herunterladen oder klonen:

   ```bash
   git clone https://github.com/AngelosDaroukakis/Sportferien_2026_PLA-1_darang/tree/main

# Benötigte Python-Pakete installieren:

pip install flask pillow mysql-connector-python


# MariaDB starten und sicherstellen, dass eine Datenbank vorhanden ist:

CREATE DATABASE photo_archive;


# Metadaten-Importer ausführen, um Bilder einzulesen:

python metadataextractor.py


# Webinterface starten:

python interface.py


# Galerie im Browser öffnen:

http://127.0.0.1:5000

# Beitrag leisten (Contributing)

Beiträge sind willkommen. Wenn du helfen möchtest:

Erstelle ein Issue für Bugs oder neue Ideen

Forke das Projekt und arbeite in einem eigenen Branch

Reiche Änderungen über einen Pull Request ein

Achte darauf, dass Code sauber formatiert und nachvollziehbar bleibt

Das Projekt ist bewusst so aufgebaut, dass es später erweitert werden kann, z.B. mit weiteren Filtern oder professionellerer Bildverwaltung.

Lizenz & Credits

Autor: AngelosDaroukakis

Dieses Projekt wurde als Sportferienprojekt im Februar 2026 umgesetzt.
