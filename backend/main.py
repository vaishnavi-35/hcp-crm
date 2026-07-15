import os
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List, Dict, Any, Optional

import models
import schemas
from database import engine, get_db, Base
from agent import process_agent_message, generate_suggested_follow_ups

# Initialize database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(title="AI-First CRM HCP Module Backend")

# Enable CORS for frontend development server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # For dev simplicity, allow all
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Seed database on startup if empty
@app.on_event("startup")
def seed_database():
    db = next(get_db())
    try:
        # Check if HCPs already exist
        if db.query(models.HCP).count() == 0:
            print("Seeding database with initial HCPs...")
            hcps = [
                models.HCP(name="Dr. Sarah Connor", specialty="Oncology", email="sarah.connor@metrooncology.com", phone="+1-555-0192", clinic_address="Metro Oncology Center, Suite 400"),
                models.HCP(name="Dr. Rajesh Sharma", specialty="Cardiology", email="rsharma@citycardio.org", phone="+1-555-0143", clinic_address="City Cardiology Clinic, Bldg B"),
                models.HCP(name="Dr. Amanda Wall", specialty="Pediatrics", email="amanda.wall@childrenshealth.net", phone="+1-555-0187", clinic_address="Children's Health Hospital, Ward 3"),
                models.HCP(name="Dr. David Banner", specialty="Endocrinology", email="dbanner@bannerendocrine.com", phone="+1-555-0105", clinic_address="Banner Endocrine Care, 5th Ave"),
                models.HCP(name="Dr. Charles Xavier", specialty="Neurology", email="cxavier@xavierinstitute.edu", phone="+1-555-0167", clinic_address="Xavier Neurology Institute, Westchester"),
            ]
            db.add_all(hcps)
            db.commit()

        # Check if Materials exist
        if db.query(models.Material).count() == 0:
            print("Seeding database with materials...")
            materials = [
                models.Material(name="Product Brochure", type="Brochure"),
                models.Material(name="OncoBoost Phase III PDF", type="Brochure"),
                models.Material(name="Clinical Sample Pack", type="Sample"),
                models.Material(name="CardiShield Dosage Guide", type="Brochure"),
                models.Material(name="NeuroMax Safety Sheet", type="Brochure"),
            ]
            db.add_all(materials)
            db.commit()
            
    finally:
        db.close()

@app.get("/")
def read_root():
    return {
        "message": "Aethera CRM Backend API is running successfully.",
        "docs_url": "http://127.0.0.1:8000/docs",
        "frontend_url": "http://127.0.0.1:5173"
    }

# --- REST ENDPOINTS ---

@app.get("/api/hcps", response_model=List[schemas.HCPScheme])
def get_hcps(query: Optional[str] = None, db: Session = Depends(get_db)):
    if query:
        return db.query(models.HCP).filter(
            (models.HCP.name.ilike(f"%{query}%")) | 
            (models.HCP.specialty.ilike(f"%{query}%"))
        ).all()
    return db.query(models.HCP).all()

@app.get("/api/materials", response_model=List[schemas.MaterialScheme])
def get_materials(db: Session = Depends(get_db)):
    return db.query(models.Material).all()

@app.get("/api/interactions", response_model=List[schemas.InteractionScheme])
def get_interactions(db: Session = Depends(get_db)):
    return db.query(models.Interaction).order_by(models.Interaction.id.desc()).all()

@app.post("/api/interactions", response_model=schemas.InteractionScheme)
def create_interaction(data: schemas.InteractionCreate, db: Session = Depends(get_db)):
    # Verify HCP exists
    hcp = db.query(models.HCP).filter(models.HCP.id == data.hcp_id).first()
    if not hcp:
        raise HTTPException(status_code=400, detail="HCP not found.")
        
    interaction = models.Interaction(
        hcp_id=data.hcp_id,
        interaction_type=data.interaction_type,
        date=data.date,
        time=data.time,
        attendees=data.attendees,
        topics_discussed=data.topics_discussed,
        sentiment=data.sentiment,
        outcomes=data.outcomes,
        follow_up_actions=data.follow_up_actions
    )
    db.add(interaction)
    db.commit()
    db.refresh(interaction)

    # Link materials
    if data.material_ids:
        for mat_id in data.material_ids:
            material = db.query(models.Material).filter(models.Material.id == mat_id).first()
            if material:
                db.execute(
                    models.interaction_materials.insert().values(
                        interaction_id=interaction.id,
                        material_id=material.id
                    )
                )
        db.commit()
        db.refresh(interaction)

    # Generate suggestions if not provided
    sugs = data.ai_suggestions
    if not sugs:
        sugs = generate_suggested_follow_ups(
            data.topics_discussed or "",
            data.outcomes or "",
            data.sentiment or "Neutral",
            hcp.name
        )

    for sug_text in sugs:
        suggestion = models.AISuggestion(
            interaction_id=interaction.id,
            suggestion_text=sug_text,
            status="Suggested"
        )
        db.add(suggestion)
    db.commit()
    db.refresh(interaction)
    
    return interaction

@app.put("/api/interactions/{id}", response_model=schemas.InteractionScheme)
def update_interaction(id: int, data: schemas.InteractionCreate, db: Session = Depends(get_db)):
    interaction = db.query(models.Interaction).filter(models.Interaction.id == id).first()
    if not interaction:
        raise HTTPException(status_code=404, detail="Interaction not found.")
        
    interaction.hcp_id = data.hcp_id
    interaction.interaction_type = data.interaction_type
    interaction.date = data.date
    interaction.time = data.time
    interaction.attendees = data.attendees
    interaction.topics_discussed = data.topics_discussed
    interaction.sentiment = data.sentiment
    interaction.outcomes = data.outcomes
    interaction.follow_up_actions = data.follow_up_actions
    
    # Update materials
    db.execute(models.interaction_materials.delete().where(models.interaction_materials.c.interaction_id == interaction.id))
    db.commit()
    
    if data.material_ids:
        for mat_id in data.material_ids:
            db.execute(
                models.interaction_materials.insert().values(
                    interaction_id=interaction.id,
                    material_id=mat_id
                )
            )
        db.commit()
        
    # Re-generate or preserve suggestions
    # For simplicity, preserve existing or generate if empty
    if not interaction.ai_suggestions:
        hcp = db.query(models.HCP).filter(models.HCP.id == data.hcp_id).first()
        sugs = generate_suggested_follow_ups(
            data.topics_discussed or "",
            data.outcomes or "",
            data.sentiment or "Neutral",
            hcp.name if hcp else "doctor"
        )
        for sug_text in sugs:
            suggestion = models.AISuggestion(
                interaction_id=interaction.id,
                suggestion_text=sug_text,
                status="Suggested"
            )
            db.add(suggestion)
        db.commit()

    db.refresh(interaction)
    return interaction

# --- VOICE NOTE TRANSCRIBER SIMULATOR ---
@app.post("/api/voice-transcribe")
def transcribe_voice_note(consent: bool):
    if not consent:
        raise HTTPException(status_code=400, detail="Consent is required to process audio notes.")
        
    # Simulate a life-science/pharmaceutical sales conversation note transcript
    sample_transcripts = [
        "Met with Dr. Sarah Connor at the Metro Oncology Clinic. We discussed the latest clinical trial data for OncoBoost Phase III. The efficacy looks solid. She requested the trial PDF and was highly positive. We should schedule a follow-up meeting in 2 weeks to discuss sample availability.",
        "Had a brief discussion with Dr. Rajesh Sharma. Walked him through the CardiShield dosage guide. He expressed neutral sentiment and noted he would review it with his team. Need to check back next month.",
        "Delivered child dosage safety pamphlet to Dr. Amanda Wall at Children's Health. She was concerned about safety reports in children under 5, but overall positive on the formulation. Follow up next week.",
    ]
    
    import random
    selected = random.choice(sample_transcripts)
    
    # We return the transcription text
    return {
        "success": True,
        "transcript": selected,
        "summary": "Topics: Product safety and dosage. Sentiment: Positive/Neutral. Actions: Send clinical trial data."
    }

# --- CHAT / LANGGRAPH AGENT ENDPOINT ---
@app.post("/api/chat", response_model=schemas.AgentResponse)
def chat_with_agent(req: schemas.AgentRequest):
    # Form state dict mapping
    current_state = {}
    if req.form_state:
        current_state = req.form_state.dict()
        
    res = process_agent_message(req.message, current_state)
    
    # Map back to schemas.AgentResponse
    form_out = schemas.FormState(**res["form_state"])
    return schemas.AgentResponse(
        response=res["response"],
        form_state=form_out,
        tool_calls=res["tool_calls"]
    )
