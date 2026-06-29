from flask import Flask, request, jsonify, render_template
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash, check_password_hash
import uuid

from config import Config
from models import db, User, Session

app = Flask(__name__)
app.config.from_object(Config)
CORS(app)

db.init_app(app)


def token_required():
    auth = request.headers.get("Authorization")

    if not auth or not auth.startswith("Bearer "):
        return None, jsonify({"error": "Token manquant"}), 401

    token = auth.split(" ")[1]

    session = Session.query.filter_by(token=token).first()

    if not session:
        return None, jsonify({"error": "Token invalide"}), 401

    if datetime.utcnow() - session.last_activity > timedelta(seconds=30):
        db.session.delete(session)
        db.session.commit()
        return None, jsonify({"error": "Token expiré"}), 401

    session.last_activity = datetime.utcnow()
    db.session.commit()

    return session.user_id, None, None



@app.route("/register", methods=["POST"])
def register():
    data = request.get_json()

    if not data:
        return jsonify({"error": "Données manquantes"}), 400

    if User.query.filter_by(username=data["username"]).first():
        return jsonify({"error": "Utilisateur existe déjà"}), 400

    user = User(
        username=data["username"],
        password=generate_password_hash(data["password"])
    )

    db.session.add(user)
    db.session.commit()

    return jsonify({"message": "Utilisateur créé avec succès"}), 201



@app.route("/login", methods=["POST"])
def login():
    data = request.get_json()

    user = User.query.filter_by(username=data["username"]).first()

    if not user or not check_password_hash(user.password, data["password"]):
        return jsonify({"error": "Identifiants incorrects"}), 401

    Session.query.filter_by(user_id=user.id).delete()

    token = str(uuid.uuid4())

    session = Session(
        token=token,
        user_id=user.id,
        last_activity=datetime.utcnow()
    )

    db.session.add(session)
    db.session.commit()

    return jsonify({
        "message": "Connexion réussie",
        "token": token,
        "expires_in": 30
    })



@app.route("/")
def login_page():
    return render_template("login.html")

@app.route("/register")
def register_page():
    return render_template("register.html")

@app.route("/dashboard")
def dashboard_page():
    return render_template("dashboard.html")


@app.route("/activity", methods=["GET", "POST"])
def activity():
    user_id, error, status = token_required()
    if error:
        return error, status
    
    return jsonify({"message": "Activité enregistrée"}), 200


@app.route("/verify-password", methods=["GET", "POST"])
def verify_password():
    user_id, error, status = token_required()
    if error:
        return error, status
    
    data = request.get_json()
    user = User.query.get(user_id)
    
    if user and check_password_hash(user.password, data["password"]):
        return jsonify({"success": True}), 200
    else:
        return jsonify({"success": False}), 401


@app.route("/logout", methods=["GET", "POST"])
def logout():
    user_id, error, status = token_required()
    if error:
        return error, status
    
    Session.query.filter_by(user_id=user_id).delete()
    db.session.commit()
    
    return jsonify({"message": "Déconnecté"}), 200


if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)