import os
import sys
from database import Base, engine, SessionLocal
import models
from agent import process_agent_message

def run_tests():
    print("Initializing test database...")
    Base.metadata.create_all(bind=engine)
    
    db = SessionLocal()
    try:
        # Seed test data if empty
        if db.query(models.HCP).count() == 0:
            print("Seeding test HCPs...")
            test_hcp = models.HCP(
                name="Dr. Sarah Connor",
                specialty="Oncology",
                email="sarah@metroonc.com",
                phone="12345",
                clinic_address="Metro Oncology Clinic"
            )
            db.add(test_hcp)
            
            test_material = models.Material(name="Product Brochure", type="Brochure")
            db.add(test_material)
            
            db.commit()
            print("Test data seeded.")
            
        print("\n--- Test 1: Chat interaction parsing (Log) ---")
        prompt = "I met with Dr. Sarah Connor today at 3 PM. We discussed clinical efficacy of OncoBoost. She was positive, shared a Product Brochure, and we agreed to follow up next week."
        print(f"User Prompt: '{prompt}'")
        
        # Test agent processing
        response = process_agent_message(prompt, current_state=None)
        print("Agent Response:")
        print(response["response"])
        print("\nUpdated Form State:")
        print(response["form_state"])
        print("\nTool Calls Made:")
        print(response["tool_calls"])
        
        assert "log_interaction_tool" in response["tool_calls"], "Failed: log_interaction_tool was not called."
        assert response["form_state"]["hcp_name"] == "Dr. Sarah Connor", "Failed: HCP name not extracted."
        assert response["form_state"]["sentiment"] == "Positive", "Failed: Sentiment not extracted."
        assert "Product Brochure" in response["form_state"]["materials_shared"], "Failed: Materials shared not extracted."
        
        print("\n--- Test 2: Search HCP details ---")
        prompt_search = "search for Dr. Sarah"
        print(f"User Prompt: '{prompt_search}'")
        response_search = process_agent_message(prompt_search, current_state=None)
        print("Agent Response:")
        print(response_search["response"])
        print("Tool Calls Made:", response_search["tool_calls"])
        
        assert "search_hcp_tool" in response_search["tool_calls"], "Failed: search_hcp_tool was not called."
        
        print("\n--- Test 3: Edit/update field ---")
        current_state = response["form_state"]
        prompt_edit = "Actually, update sentiment to Neutral."
        print(f"User Prompt: '{prompt_edit}'")
        response_edit = process_agent_message(prompt_edit, current_state=current_state)
        print("Agent Response:")
        print(response_edit["response"])
        print("Updated Sentiment in Form State:", response_edit["form_state"]["sentiment"])
        print("Tool Calls Made:", response_edit["tool_calls"])
        
        assert response_edit["form_state"]["sentiment"] == "Neutral", "Failed: Sentiment not updated to Neutral."
        assert "edit_interaction_tool" in response_edit["tool_calls"], "Failed: edit_interaction_tool was not called."
        
        print("\nAll tests completed successfully! LangGraph agent + database integration works perfectly.")
        
    finally:
        db.close()

if __name__ == "__main__":
    run_tests()
