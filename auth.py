"""Authentication, authorization gate, and CLI commands.

Login/register/logout are plain server-rendered Flask routes (real POST forms
with CSRF). Everything Dash serves under /app/ is protected by a before_request
gate. Roles are enforced inside callbacks via ``require_role``.
"""
import functools

import click
from flask import (
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import (
    LoginManager,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from flask_wtf.csrf import CSRFProtect

from db import db
from forms import LoginForm, RegisterForm
from models import Site, User

DASH_MOUNT = "/app/"

login_manager = LoginManager()
login_manager.login_view = "login"
csrf = CSRFProtect()


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


def init_app(server):
    login_manager.init_app(server)
    csrf.init_app(server)
    _register_routes(server)
    _register_gate(server)
    _register_cli(server)


def _register_gate(server):
    @server.before_request
    def _gate():
        path = request.path

        if path == "/":
            if current_user.is_authenticated:
                return redirect(DASH_MOUNT + "incidents")
            return redirect(url_for("login"))

        # Public/auth endpoints and static assets are always reachable.
        public_prefixes = ("/login", "/logout", "/register", "/static")
        if any(path.startswith(p) for p in public_prefixes):
            return None

        # Everything Dash serves (its pages + internal endpoints + assets)
        # requires an authenticated session.
        dash_prefixes = (DASH_MOUNT, "/_dash", "/assets")
        if any(path.startswith(p) for p in dash_prefixes):
            if not current_user.is_authenticated:
                return redirect(url_for("login"))
        return None


def _register_routes(server):
    @server.route("/login", methods=["GET", "POST"])
    def login():
        if current_user.is_authenticated:
            return redirect(DASH_MOUNT + "incidents")
        form = LoginForm()
        if form.validate_on_submit():
            user = User.query.filter_by(username=form.username.data).first()
            if user and user.check_password(form.password.data):
                login_user(user)
                return redirect(DASH_MOUNT + "incidents")
            flash("Invalid username or password.", "error")
        return render_template("login.html", form=form)

    @server.route("/logout")
    @login_required
    def logout():
        logout_user()
        flash("You have been logged out.", "info")
        return redirect(url_for("login"))

    @server.route("/register", methods=["GET", "POST"])
    @login_required
    def register():
        # Admin-only: only admins may create accounts and assign sites.
        if not current_user.is_admin:
            abort(403)
        form = RegisterForm()
        form.sites.choices = [
            (s.id, s.name) for s in Site.query.order_by(Site.name).all()
        ]
        if form.validate_on_submit():
            if User.query.filter_by(username=form.username.data).first():
                flash("Username already taken.", "error")
            elif User.query.filter_by(email=form.email.data).first():
                flash("Email already registered.", "error")
            else:
                user = User(
                    username=form.username.data,
                    email=form.email.data,
                    role=form.role.data,
                )
                user.set_password(form.password.data)
                if form.sites.data:
                    user.sites = Site.query.filter(
                        Site.id.in_(form.sites.data)
                    ).all()
                db.session.add(user)
                db.session.commit()
                flash(f"User {user.username} created.", "info")
                return redirect(url_for("register"))
        return render_template("register.html", form=form)


def require_role(*roles):
    """Decorator for Dash callbacks: enforce auth + role server-side.

    Raises PreventUpdate (imported lazily to avoid a hard dash dependency in
    non-Dash contexts) when the current user is missing or lacks the role.
    """
    def decorator(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            from dash.exceptions import PreventUpdate

            if not current_user.is_authenticated:
                raise PreventUpdate
            if roles and current_user.role not in roles:
                raise PreventUpdate
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def _register_cli(server):
    @server.cli.command("init-db")
    def init_db_command():
        """Create all tables (simple alternative to migrations)."""
        db.create_all()
        click.echo("Database tables created.")

    @server.cli.command("seed-admin")
    @click.option("--username", required=True)
    @click.option("--email", required=True)
    @click.option("--password", required=True)
    @click.option("--site", default="Headquarters", help="Initial site name to create.")
    def seed_admin_command(username, email, password, site):
        """Create an initial admin user and a starter site."""
        if User.query.filter_by(username=username).first():
            click.echo(f"User {username} already exists; skipping.")
            return
        starter_site = Site.query.filter_by(name=site).first()
        if starter_site is None:
            starter_site = Site(name=site)
            db.session.add(starter_site)
        admin = User(username=username, email=email, role="admin")
        admin.set_password(password)
        admin.sites = [starter_site]
        db.session.add(admin)
        db.session.commit()
        click.echo(f"Admin {username} created and assigned to site '{site}'.")
