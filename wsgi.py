from app import create_app

app = create_app()

if __name__ == "__main__":
    # Serveur de développement : boucle locale uniquement, sans débogueur interactif.
    # En production, l'image démarre gunicorn (voir Dockerfile).
    app.run(host="127.0.0.1", port=8000)
