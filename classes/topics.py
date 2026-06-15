import uuid
from .shared import db


class topics(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    uuid = db.Column(db.String(255))
    name = db.Column(db.String(255))
    iconClass = db.Column(db.String(255))

    def __init__(self, name, iconClass):
        self.uuid = str(uuid.uuid4())
        self.name = name
        self.iconClass = iconClass

    def __repr__(self):
        return "<id %r>" % self.id

    def serialize(self):
        return {"id": self.id, "uuid": self.uuid, "name": self.name}

