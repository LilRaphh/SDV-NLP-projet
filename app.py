from web import create_app

app = create_app()

if __name__ == "__main__":
    print("App Noms de Famille démarrée sur http://localhost:5000")
    app.run(debug=True, port=5000)
