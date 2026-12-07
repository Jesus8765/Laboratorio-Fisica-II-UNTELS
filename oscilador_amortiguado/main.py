import os
import sys
import webbrowser
from threading import Timer
from flask import Flask

# Asegura que Python encuentre 'app.py' y sus plantillas dentro de esta misma carpeta
carpeta_actual = os.path.dirname(os.path.abspath(__file__))
os.chdir(carpeta_actual)
if carpeta_actual not in sys.path:
    sys.path.insert(0, carpeta_actual)

from app import oscilador_bp

app = Flask(__name__)
app.register_blueprint(oscilador_bp)

if __name__ == "__main__":
    Timer(1.0, lambda: webbrowser.open("http://127.0.0.1:5000")).start()
    app.run(port=5000, debug=False)