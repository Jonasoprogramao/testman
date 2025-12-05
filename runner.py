# runner.py na raiz do projeto (mesmo nível da pasta grugbot)

from grugbot.main import app  # importa do pacote grugbot

if __name__ == "__main__":
    app.run(debug=True)
