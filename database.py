from flask_sqlalchemy import SQLAlchemy
import datetime

db = SQLAlchemy()

_MYSQL_TABLE_OPTIONS = {
    'mysql_engine': 'InnoDB',
    'mysql_charset': 'utf8mb4',
    'mysql_collate': 'utf8mb4_0900_ai_ci',
}

# 1. Tabla intermedia para Seguidores (Muchos a Muchos)
seguidores = db.Table('seguidores',
    db.Column('follower_id', db.String(100),
              db.ForeignKey('usuarios.id', name='seguidores_ibfk_1'), primary_key=True),
    db.Column('followed_id', db.String(100),
              db.ForeignKey('usuarios.id', name='seguidores_ibfk_2'), primary_key=True),
    db.Index('follower_id', 'follower_id'),
    db.Index('followed_id', 'followed_id'),
    **_MYSQL_TABLE_OPTIONS,
)

# 2. Tabla intermedia para Clases Favoritas (Muchos a Muchos)
favoritos = db.Table('favoritos',
    db.Column('usuario_id', db.String(100),
              db.ForeignKey('usuarios.id', name='favoritos_ibfk_1'), primary_key=True),
    db.Column('clase_id', db.String(100),
              db.ForeignKey('clases.id', name='favoritos_ibfk_2'), primary_key=True),
    db.Index('usuario_id', 'usuario_id'),
    db.Index('clase_id', 'clase_id'),
    **_MYSQL_TABLE_OPTIONS,
)

class Usuario(db.Model):
    __tablename__ = 'usuarios'
    __table_args__ = (
        db.UniqueConstraint('email', name='email'),
        db.UniqueConstraint('username', name='username'),
        _MYSQL_TABLE_OPTIONS,
    )
    id = db.Column(db.String(100), primary_key=True) # ID de Google
    email = db.Column(db.String(120), nullable=False)
    name = db.Column(db.String(100))
    username = db.Column(db.String(50))
    picture = db.Column(db.String(255))
    role = db.Column(db.String(20), default='student')
    bio = db.Column(db.Text)
    favorite_styles = db.Column(db.String(255))
    
    # Relaciones
    clases_creadas = db.relationship('Clase', backref='instructor', lazy=True)
    
    # Relación de seguidores (Self-referential)
    # El backref='followers' permite llamar a user.followers
    following = db.relationship(
        'Usuario', secondary=seguidores,
        primaryjoin=(seguidores.c.follower_id == id),
        secondaryjoin=(seguidores.c.followed_id == id),
        backref=db.backref('followers', lazy='dynamic'), lazy='dynamic'
    )

    # Relación para clases favoritas
    clases_favoritas = db.relationship(
        'Clase', 
        secondary=favoritos, 
        backref='usuarios_que_les_gusta' # Esto soluciona el AttributeError en clases.py
    )

class Clase(db.Model):
    __tablename__ = 'clases'
    __table_args__ = (
        db.Index('publisherId', 'publisherId'),
        db.Index('ix_clases_post_type_event_date', 'postType', 'eventDate'),
        _MYSQL_TABLE_OPTIONS,
    )
    id = db.Column(db.String(100), primary_key=True)
    publisherId = db.Column(
        db.String(100), db.ForeignKey('usuarios.id', name='clases_ibfk_1'), nullable=False
    )
    name = db.Column(db.String(100))
    description = db.Column(db.Text)
    style = db.Column(db.String(50))
    difficulty = db.Column(db.String(50))
    thumbnailUrl = db.Column(db.String(255))
    videoUrl = db.Column(db.String(255))
    duration = db.Column(db.Integer)
    publishDate = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    discipline = db.Column(db.String(50))
    subdiscipline = db.Column(db.String(80))
    startTime = db.Column(db.String(10))
    endTime = db.Column(db.String(10))
    postType = db.Column(db.String(20), nullable=False, server_default='class')
    isFree = db.Column(db.Boolean, nullable=False, server_default=db.false())
    price = db.Column(db.Numeric(10, 2))
    currency = db.Column(db.String(3))
    eventDate = db.Column(db.DateTime)
    location = db.Column(db.String(150))
    address = db.Column(db.String(255))
    spotifyPlaylistUrl = db.Column(db.String(255))
