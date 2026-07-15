from sqlalchemy import Column, Integer, String, ForeignKey, Table, DateTime
from sqlalchemy.orm import relationship
from database import Base

# Association table for interactions and materials
interaction_materials = Table(
    "interaction_materials",
    Base.metadata,
    Column("interaction_id", Integer, ForeignKey("interactions.id", ondelete="CASCADE"), primary_key=True),
    Column("material_id", Integer, ForeignKey("materials.id", ondelete="CASCADE"), primary_key=True),
)

class HCP(Base):
    __tablename__ = "hcps"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True, nullable=False)
    specialty = Column(String, index=True)
    email = Column(String)
    phone = Column(String)
    clinic_address = Column(String)

    # Relationships
    interactions = relationship("Interaction", back_populates="hcp", cascade="all, delete-orphan")

class Material(Base):
    __tablename__ = "materials"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False, unique=True)
    type = Column(String)  # 'Brochure' or 'Sample'

class Interaction(Base):
    __tablename__ = "interactions"

    id = Column(Integer, primary_key=True, index=True)
    hcp_id = Column(Integer, ForeignKey("hcps.id", ondelete="CASCADE"), nullable=False)
    interaction_type = Column(String, nullable=False)  # 'Meeting', 'Email', 'Call'
    date = Column(String, nullable=False)  # YYYY-MM-DD
    time = Column(String, nullable=False)  # HH:MM
    attendees = Column(String)  # Comma-separated names
    topics_discussed = Column(String)
    sentiment = Column(String)  # 'Positive', 'Neutral', 'Negative'
    outcomes = Column(String)
    follow_up_actions = Column(String)

    # Relationships
    hcp = relationship("HCP", back_populates="interactions")
    materials_shared = relationship("Material", secondary=interaction_materials)
    ai_suggestions = relationship("AISuggestion", back_populates="interaction", cascade="all, delete-orphan")

class AISuggestion(Base):
    __tablename__ = "ai_suggestions"

    id = Column(Integer, primary_key=True, index=True)
    interaction_id = Column(Integer, ForeignKey("interactions.id", ondelete="CASCADE"), nullable=False)
    suggestion_text = Column(String, nullable=False)
    status = Column(String, default="Suggested")  # 'Suggested', 'Accepted', 'Dismissed'

    # Relationships
    interaction = relationship("Interaction", back_populates="ai_suggestions")
