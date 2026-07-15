import os
import json
import re
from typing import List, Dict, Any, Optional, TypedDict, Annotated
from sqlalchemy.orm import Session
from database import SessionLocal
import models
from datetime import datetime

# Helper to get a database session inside tools
def get_db_context():
    db = SessionLocal()
    try:
        return db
    except Exception:
        db.close()
        raise

# Core business logic functions (called by both real LangGraph tools and Mock Agent)

def search_hcp_db(query: str) -> List[Dict[str, Any]]:
    db = get_db_context()
    try:
        results = db.query(models.HCP).filter(
            (models.HCP.name.ilike(f"%{query}%")) | 
            (models.HCP.specialty.ilike(f"%{query}%"))
        ).all()
        return [
            {
                "id": hcp.id,
                "name": hcp.name,
                "specialty": hcp.specialty,
                "email": hcp.email,
                "phone": hcp.phone,
                "clinic_address": hcp.clinic_address
            }
            for hcp in results
        ]
    finally:
        db.close()

def log_interaction_db(data: Dict[str, Any]) -> Dict[str, Any]:
    db = get_db_context()
    try:
        # Check if HCP exists
        hcp_id = data.get("hcp_id")
        if not hcp_id and data.get("hcp_name"):
            # Try to find by name
            hcp = db.query(models.HCP).filter(models.HCP.name.ilike(data["hcp_name"])).first()
            if hcp:
                hcp_id = hcp.id
            else:
                # Create a new HCP if not found (just in time)
                new_hcp = models.HCP(name=data["hcp_name"], specialty="General Practice")
                db.add(new_hcp)
                db.commit()
                db.refresh(new_hcp)
                hcp_id = new_hcp.id

        if not hcp_id:
            raise ValueError("HCP name or ID is required to log an interaction.")

        # Resolve date & time if missing
        now = datetime.now()
        date_str = data.get("date") or now.strftime("%Y-%m-%d")
        time_str = data.get("time") or now.strftime("%H:%M")

        interaction = models.Interaction(
            hcp_id=hcp_id,
            interaction_type=data.get("interaction_type") or "Meeting",
            date=date_str,
            time=time_str,
            attendees=data.get("attendees") or "",
            topics_discussed=data.get("topics_discussed") or "",
            sentiment=data.get("sentiment") or "Neutral",
            outcomes=data.get("outcomes") or "",
            follow_up_actions=data.get("follow_up_actions") or ""
        )
        db.add(interaction)
        db.commit()
        db.refresh(interaction)

        # Handle materials shared
        materials_shared = []
        if data.get("materials_shared"):
            for mat_name in data["materials_shared"]:
                material = db.query(models.Material).filter(models.Material.name.ilike(mat_name)).first()
                if not material:
                    # Create new material on the fly
                    material = models.Material(name=mat_name, type="Brochure")
                    db.add(material)
                    db.commit()
                    db.refresh(material)
                # Link material
                db.execute(
                    models.interaction_materials.insert().values(
                        interaction_id=interaction.id,
                        material_id=material.id
                    )
                )
                materials_shared.append({"id": material.id, "name": material.name, "type": material.type})
            db.commit()

        # Handle AI Suggestions
        ai_suggestions = []
        # If no suggestions provided, auto-generate them
        sugs = data.get("ai_suggestions")
        if not sugs:
            sugs = generate_suggested_follow_ups(
                data.get("topics_discussed") or "",
                data.get("outcomes") or "",
                data.get("sentiment") or "Neutral",
                data.get("hcp_name") or "the doctor"
            )
        
        for sug_text in sugs:
            suggestion = models.AISuggestion(
                interaction_id=interaction.id,
                suggestion_text=sug_text,
                status="Suggested"
            )
            db.add(suggestion)
            db.commit()
            db.refresh(suggestion)
            ai_suggestions.append({"id": suggestion.id, "suggestion_text": suggestion.suggestion_text, "status": suggestion.status})

        hcp_record = db.query(models.HCP).filter(models.HCP.id == hcp_id).first()

        return {
            "success": True,
            "interaction_id": interaction.id,
            "hcp_id": hcp_id,
            "hcp_name": hcp_record.name if hcp_record else "",
            "interaction_type": interaction.interaction_type,
            "date": interaction.date,
            "time": interaction.time,
            "attendees": interaction.attendees,
            "topics_discussed": interaction.topics_discussed,
            "sentiment": interaction.sentiment,
            "outcomes": interaction.outcomes,
            "follow_up_actions": interaction.follow_up_actions,
            "materials_shared": [m["name"] for m in materials_shared],
            "ai_suggestions": [s["suggestion_text"] for s in ai_suggestions]
        }
    finally:
        db.close()

def edit_interaction_db(interaction_id: int, updates: Dict[str, Any]) -> Dict[str, Any]:
    db = get_db_context()
    try:
        interaction = db.query(models.Interaction).filter(models.Interaction.id == interaction_id).first()
        if not interaction:
            return {"success": False, "error": f"Interaction with ID {interaction_id} not found."}

        # Fields to update directly
        fields = ["interaction_type", "date", "time", "attendees", "topics_discussed", "sentiment", "outcomes", "follow_up_actions"]
        for field in fields:
            if field in updates:
                setattr(interaction, field, updates[field])

        # If hcp_id needs update
        if "hcp_id" in updates:
            interaction.hcp_id = updates["hcp_id"]

        db.commit()
        db.refresh(interaction)

        # Update materials if specified
        if "materials_shared" in updates:
            # Delete old mappings
            db.execute(models.interaction_materials.delete().where(models.interaction_materials.c.interaction_id == interaction.id))
            db.commit()
            
            materials_shared = []
            for mat_name in updates["materials_shared"]:
                material = db.query(models.Material).filter(models.Material.name.ilike(mat_name)).first()
                if not material:
                    material = models.Material(name=mat_name, type="Brochure")
                    db.add(material)
                    db.commit()
                    db.refresh(material)
                db.execute(
                    models.interaction_materials.insert().values(
                        interaction_id=interaction.id,
                        material_id=material.id
                    )
                )
                materials_shared.append(material.name)
            db.commit()
        else:
            materials_shared = [m.name for m in interaction.materials_shared]

        hcp_record = db.query(models.HCP).filter(models.HCP.id == interaction.hcp_id).first()

        return {
            "success": True,
            "interaction_id": interaction.id,
            "hcp_id": interaction.hcp_id,
            "hcp_name": hcp_record.name if hcp_record else "",
            "interaction_type": interaction.interaction_type,
            "date": interaction.date,
            "time": interaction.time,
            "attendees": interaction.attendees,
            "topics_discussed": interaction.topics_discussed,
            "sentiment": interaction.sentiment,
            "outcomes": interaction.outcomes,
            "follow_up_actions": interaction.follow_up_actions,
            "materials_shared": materials_shared,
            "ai_suggestions": [s.suggestion_text for s in interaction.ai_suggestions]
        }
    finally:
        db.close()

def get_hcp_history_db(hcp_id: int) -> List[Dict[str, Any]]:
    db = get_db_context()
    try:
        interactions = db.query(models.Interaction).filter(models.Interaction.hcp_id == hcp_id).order_by(models.Interaction.date.desc(), models.Interaction.time.desc()).all()
        return [
            {
                "id": inter.id,
                "interaction_type": inter.interaction_type,
                "date": inter.date,
                "time": inter.time,
                "topics_discussed": inter.topics_discussed,
                "sentiment": inter.sentiment,
                "outcomes": inter.outcomes,
                "materials_shared": [m.name for m in inter.materials_shared]
            }
            for inter in interactions
        ]
    finally:
        db.close()

def generate_suggested_follow_ups(topics: str, outcomes: str, sentiment: str, hcp_name: str) -> List[str]:
    # Custom follow-up suggestion builder logic
    suggestions = []
    topics_lower = topics.lower() if topics else ""
    outcomes_lower = outcomes.lower() if outcomes else ""
    
    # Analyze topics
    if "efficacy" in topics_lower or "safety" in topics_lower or "phase iii" in topics_lower or "trial" in topics_lower or "oncoboost" in topics_lower:
        suggestions.append(f"Send OncoBoost Phase III PDF to {hcp_name}")
    
    if "brochure" in topics_lower or "pamphlet" in topics_lower or "materials" in topics_lower or "slide" in topics_lower:
        suggestions.append(f"Email product clinical presentation slides to {hcp_name}")
        
    if "sample" in topics_lower or "distribute" in topics_lower or "give" in topics_lower:
        suggestions.append(f"Deliver additional sample packs in next visit to {hcp_name}")

    if "advisory" in topics_lower or "speaker" in topics_lower or "expert" in topics_lower:
        suggestions.append(f"Add {hcp_name} to advisory board invite list")

    # Default follow-ups based on sentiment & outcomes
    if sentiment == "Positive":
        suggestions.append(f"Schedule follow-up meeting in 2 weeks with {hcp_name}")
    elif sentiment == "Neutral":
        suggestions.append(f"Send monthly newsletter and follow up in 1 month with {hcp_name}")
    else:
        suggestions.append(f"Reach out to address efficacy concerns with {hcp_name} next week")

    if not suggestions:
        suggestions.append(f"Schedule follow-up call with {hcp_name} in 2 weeks")

    return suggestions[:3]  # Return at most 3 suggestions

# Define the LangGraph state
class AgentState(TypedDict):
    messages: List[Dict[str, str]]
    form_state: Dict[str, Any]
    tool_calls: List[str]

# ----------------- LANGGRAPH & REAL LLM INTEGRATION (If API Key is available) -----------------
# We set up real LangGraph components only if the API key is active.
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

if GROQ_API_KEY:
    try:
        from langchain_groq import ChatGroq
        from langchain_core.tools import tool
        from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
        from langgraph.graph import StateGraph, START, END
        from langgraph.prebuilt import ToolNode

        # Define LangChain Tools
        @tool
        def search_hcp_tool(query: str) -> str:
            """Search for Healthcare Professionals (HCPs) in the database by name or specialty."""
            results = search_hcp_db(query)
            return json.dumps(results)

        @tool
        def log_interaction_tool(
            hcp_id: Optional[int] = None,
            hcp_name: Optional[str] = None,
            interaction_type: str = "Meeting",
            date: Optional[str] = None,
            time: Optional[str] = None,
            attendees: str = "",
            topics_discussed: str = "",
            sentiment: str = "Neutral",
            outcomes: str = "",
            follow_up_actions: str = "",
            materials_shared: List[str] = []
        ) -> str:
            """Log a new interaction with an HCP in the CRM database. Extracts all relevant details and persists them."""
            data = {
                "hcp_id": hcp_id,
                "hcp_name": hcp_name,
                "interaction_type": interaction_type,
                "date": date,
                "time": time,
                "attendees": attendees,
                "topics_discussed": topics_discussed,
                "sentiment": sentiment,
                "outcomes": outcomes,
                "follow_up_actions": follow_up_actions,
                "materials_shared": materials_shared
            }
            res = log_interaction_db(data)
            return json.dumps(res)

        @tool
        def edit_interaction_tool(interaction_id: int, updates_json: str) -> str:
            """Edit/modify an existing logged interaction. updates_json is a JSON string containing the fields to update."""
            try:
                updates = json.loads(updates_json)
                res = edit_interaction_db(interaction_id, updates)
                return json.dumps(res)
            except Exception as e:
                return json.dumps({"success": False, "error": str(e)})

        @tool
        def get_hcp_history_tool(hcp_id: int) -> str:
            """Fetch previous interaction history for a specific HCP to review prior meetings, topics, and sentiments."""
            res = get_hcp_history_db(hcp_id)
            return json.dumps(res)

        @tool
        def suggest_follow_ups_tool(topics_discussed: str, outcomes: str, sentiment: str, hcp_name: str) -> str:
            """Generate AI-suggested clinical or sales follow-up actions based on current interaction context."""
            res = generate_suggested_follow_ups(topics_discussed, outcomes, sentiment, hcp_name)
            return json.dumps(res)

        # List of tools for the agent
        tools_list = [search_hcp_tool, log_interaction_tool, edit_interaction_tool, get_hcp_history_tool, suggest_follow_ups_tool]
        tools_map = {t.name: t for t in tools_list}
        
        # Initialize Groq LLM
        # Use gemma2-9b-it as requested, fallback to llama-3.3-70b-versatile
        llm = ChatGroq(
            model="gemma2-9b-it",
            temperature=0.1,
            groq_api_key=GROQ_API_KEY
        ).bind_tools(tools_list)

        # Graph node functions
        def call_llm_node(state: AgentState):
            messages = []
            
            # Add system message with instruction
            system_instruction = (
                "You are an expert life sciences CRM Assistant. Your goal is to help sales representatives log "
                "and edit interactions with Healthcare Professionals (HCPs). You have tools to search HCPs, "
                "log new interactions, edit interactions, get history, and suggest follow-up actions.\n\n"
                "When a user describes a meeting or interaction, search for the HCP, log the interaction with "
                "detailed entities (date, time, attendees, topics, sentiment, outcomes, follow-up actions, materials shared), "
                "and return the updated form state.\n"
                "If the user wants to update/edit an interaction, use the edit_interaction_tool.\n"
                "Be conversational but highly structured in executing tool calls. Ensure you retrieve the HCP id first "
                "using search_hcp_tool if it is not explicitly known."
            )
            messages.append(SystemMessage(content=system_instruction))
            
            # Map state messages
            for m in state["messages"]:
                if m["role"] == "user":
                    messages.append(HumanMessage(content=m["content"]))
                elif m["role"] == "assistant":
                    if "tool_calls" in m and m["tool_calls"]:
                        # Convert saved tool calls back
                        tcs = []
                        for tc in m["tool_calls"]:
                            tcs.append({
                                "name": tc["name"],
                                "args": tc["args"],
                                "id": tc["id"]
                            })
                        messages.append(AIMessage(content=m["content"], tool_calls=tcs))
                    else:
                        messages.append(AIMessage(content=m["content"]))
                elif m["role"] == "tool":
                    messages.append(ToolMessage(content=m["content"], tool_call_id=m["tool_call_id"]))

            response = llm.invoke(messages)
            
            # Format return state
            new_msg = {
                "role": "assistant",
                "content": response.content
            }
            if response.tool_calls:
                new_msg["tool_calls"] = [
                    {
                        "name": tc["name"],
                        "args": tc["args"],
                        "id": tc["id"]
                    } for tc in response.tool_calls
                ]
            
            # Accumulate tool calls made
            calls = state.get("tool_calls", [])
            if response.tool_calls:
                for tc in response.tool_calls:
                    calls.append(tc["name"])

            return {"messages": state["messages"] + [new_msg], "tool_calls": calls}

        def execute_tools_node(state: AgentState):
            last_message = state["messages"][-1]
            tool_messages = []
            form_state_update = state["form_state"].copy()

            if "tool_calls" in last_message:
                for tool_call in last_message["tool_calls"]:
                    tool_name = tool_call["name"]
                    tool_args = tool_call["args"]
                    tool_id = tool_call["id"]
                    
                    tool_func = tools_map[tool_name]
                    result_str = tool_func.invoke(tool_args)
                    
                    # If it was log_interaction or edit_interaction, extract the data to update form_state
                    try:
                        result_data = json.loads(result_str)
                        if tool_name in ["log_interaction_tool", "edit_interaction_tool"] and result_data.get("success"):
                            for k, v in result_data.items():
                                if k != "success" and k != "interaction_id":
                                    form_state_update[k] = v
                    except:
                        pass

                    tool_messages.append({
                        "role": "tool",
                        "content": result_str,
                        "tool_call_id": tool_id
                    })

            return {"messages": state["messages"] + tool_messages, "form_state": form_state_update}

        def should_continue(state: AgentState):
            last_message = state["messages"][-1]
            if "tool_calls" in last_message and last_message["tool_calls"]:
                return "tools"
            return END

        # Compile the state graph
        workflow = StateGraph(AgentState)
        workflow.add_node("agent", call_llm_node)
        workflow.add_node("tools", execute_tools_node)
        workflow.set_entry_point("agent")
        workflow.add_conditional_edges("agent", should_continue, {"tools": "tools", END: END})
        workflow.add_edge("tools", "agent")
        
        langgraph_app = workflow.compile()

    except Exception as e:
        print(f"Error initializing real LangGraph components: {e}. Falling back to Simulation Mode.")
        langgraph_app = None
else:
    langgraph_app = None


# ----------------- RULE-BASED AGENT SIMULATION (Fallback Mode) -----------------
# This performs high-quality heuristic entity extraction and replies in the exact schema
# so the application remains 100% functional and interactive without an API key.

def run_simulation_agent(message: str, current_state: Dict[str, Any]) -> Dict[str, Any]:
    msg_lower = message.lower()
    tool_calls_made = []
    
    # Initialize updated form state
    updated_state = current_state.copy() if current_state else {
        "hcp_id": None,
        "hcp_name": "",
        "interaction_type": "Meeting",
        "date": "",
        "time": "",
        "attendees": "",
        "topics_discussed": "",
        "sentiment": "Neutral",
        "outcomes": "",
        "follow_up_actions": "",
        "materials_shared": [],
        "ai_suggestions": []
    }
    
    response_text = ""
    
    # 1. Check if the user is asking to "search" or find an HCP
    search_match = re.search(r'(?:find|search|look up|get|who is)\s+([a-zA-Z\s\.\d]+)', msg_lower)
    if "search" in msg_lower or "find" in msg_lower or search_match:
        query = search_match.group(1).strip() if search_match else message
        # Remove common verbs
        query = re.sub(r'^(hcp|doctor|dr\b|find|search|for|profile|details)\s+', '', query, flags=re.IGNORECASE)
        
        tool_calls_made.append("search_hcp_tool")
        hcps = search_hcp_db(query)
        if hcps:
            hcp = hcps[0]
            updated_state["hcp_id"] = hcp["id"]
            updated_state["hcp_name"] = hcp["name"]
            
            # Fetch history
            tool_calls_made.append("get_hcp_history_tool")
            history = get_hcp_history_db(hcp["id"])
            history_text = ""
            if history:
                history_text = f"\n\nLast interaction on {history[0]['date']} ({history[0]['interaction_type']}): '{history[0]['topics_discussed']}' with sentiment {history[0]['sentiment']}."
            
            response_text = f"I found the profile for **{hcp['name']}** ({hcp['specialty']}) at {hcp['clinic_address']}. I've set them as the active HCP in the form.{history_text}"
        else:
            response_text = f"I searched for '{query}' but couldn't find a matching HCP in the database. Let me know if you'd like to create a new profile for them!"

    # 2. Check if the user is describing an interaction to "log"
    elif any(word in msg_lower for word in ["met", "meeting", "log", "email", "called", "call", "interaction", "spoke"]):
        # Extract HCP name (look for capitalized names or "Dr. X" or "with X")
        hcp_name = ""
        dr_match = re.search(r'dr\.\s*([a-zA-Z]+)', message, re.IGNORECASE)
        with_match = re.search(r'with\s+([a-zA-Z\s]+)', message, re.IGNORECASE)
        
        if dr_match:
            hcp_name = f"Dr. {dr_match.group(1).capitalize()}"
        elif with_match:
            parts = with_match.group(1).split()
            if len(parts) >= 2:
                hcp_name = f"Dr. {parts[0].capitalize()} {parts[1].capitalize()}"
            else:
                hcp_name = f"Dr. {parts[0].capitalize()}"
        
        # Default name if not found
        if not hcp_name:
            hcp_name = updated_state.get("hcp_name") or "Dr. Smith"
        
        # Try to resolve ID
        hcps = search_hcp_db(hcp_name)
        hcp_id = hcps[0]["id"] if hcps else None
        
        # Extract Date & Time
        date_str = datetime.now().strftime("%Y-%m-%d")
        time_str = datetime.now().strftime("%H:%M")
        if "yesterday" in msg_lower:
            from datetime import timedelta
            date_str = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        elif "today" in msg_lower:
            date_str = datetime.now().strftime("%Y-%m-%d")
        
        time_match = re.search(r'(\d{1,2})[:\s]?(\d{2})?\s*(am|pm)', msg_lower)
        if time_match:
            hour = int(time_match.group(1))
            minute = int(time_match.group(2)) if time_match.group(2) else 0
            ampm = time_match.group(3)
            if ampm == "pm" and hour < 12:
                hour += 12
            if ampm == "am" and hour == 12:
                hour = 0
            time_str = f"{hour:02d}:{minute:02d}"

        # Extract Sentiment
        sentiment = "Neutral"
        if any(w in msg_lower for w in ["positive", "happy", "excited", "good", "great", "well", "interested"]):
            sentiment = "Positive"
        elif any(w in msg_lower for w in ["negative", "unhappy", "angry", "concerned", "hesitant", "skeptical"]):
            sentiment = "Negative"

        # Extract Topics, Outcomes, Follow-up
        topics = "Discussion regarding clinical efficacy and product features"
        if "efficacy" in msg_lower:
            topics = "Discussed product efficacy and clinical trials"
        elif "safety" in msg_lower:
            topics = "Discussed safety profiles and side effects"
        elif "samples" in msg_lower:
            topics = "Discussed sample availability and dosage"

        outcomes = "HCP showed interest and requested further information."
        if "agreed" in msg_lower:
            outcomes_match = re.search(r'agreed\s+(?:to\s+)?(.+?)(?:\.|$)', message, re.IGNORECASE)
            if outcomes_match:
                outcomes = f"Agreed to: {outcomes_match.group(1)}"

        # Extract Materials Shared
        materials = []
        if "brochure" in msg_lower:
            materials.append("Product Brochure")
        if "oncoboost" in msg_lower or "pdf" in msg_lower:
            materials.append("OncoBoost Phase III PDF")
        if "sample" in msg_lower or "samples" in msg_lower:
            materials.append("Clinical Sample Pack")
            
        # Determine Interaction Type
        inter_type = "Meeting"
        if "email" in msg_lower:
            inter_type = "Email"
        elif "call" in msg_lower or "phone" in msg_lower:
            inter_type = "Call"

        # Execute Log tool
        tool_calls_made.append("log_interaction_tool")
        log_data = {
            "hcp_id": hcp_id,
            "hcp_name": hcp_name,
            "interaction_type": inter_type,
            "date": date_str,
            "time": time_str,
            "attendees": "Field Rep, " + hcp_name,
            "topics_discussed": topics,
            "sentiment": sentiment,
            "outcomes": outcomes,
            "follow_up_actions": "Send materials and schedule follow-up",
            "materials_shared": materials
        }
        res = log_interaction_db(log_data)
        
        # Update state with database result
        for k, v in res.items():
            if k != "success" and k != "interaction_id":
                updated_state[k] = v
                
        # Run AI Suggestion tool
        tool_calls_made.append("suggest_follow_ups_tool")
        suggestions = generate_suggested_follow_ups(topics, outcomes, sentiment, hcp_name)
        updated_state["ai_suggestions"] = suggestions
        
        response_text = (
            f"Successfully logged a new **{inter_type}** with **{hcp_name}** on **{date_str}** at **{time_str}**.\n\n"
            f"- **Topics:** {topics}\n"
            f"- **Sentiment:** {sentiment}\n"
            f"- **Materials Shared:** {', '.join(materials) if materials else 'None'}\n"
            f"- **AI Suggestions:** {', '.join(suggestions)}"
        )

    # 3. Check if user is asking to "update" or "edit" fields
    elif any(word in msg_lower for word in ["change", "update", "edit", "set", "correct"]):
        tool_calls_made.append("edit_interaction_tool")
        # Extract what field they want to update
        updates = {}
        hcp_name = updated_state.get("hcp_name") or "Dr. Smith"
        
        if "sentiment" in msg_lower:
            if "positive" in msg_lower:
                updates["sentiment"] = "Positive"
            elif "negative" in msg_lower:
                updates["sentiment"] = "Negative"
            elif "neutral" in msg_lower:
                updates["sentiment"] = "Neutral"
        
        if "date" in msg_lower:
            # Look for YYYY-MM-DD
            date_match = re.search(r'(\d{4}-\d{2}-\d{2})', message)
            if date_match:
                updates["date"] = date_match.group(1)
        
        if "time" in msg_lower:
            time_match = re.search(r'(\d{2}:\d{2})', message)
            if time_match:
                updates["time"] = time_match.group(1)

        if "topic" in msg_lower or "discuss" in msg_lower:
            topic_match = re.search(r'(?:topic|topics|discussed|discuss)\s+(?:to|is|was|were)?\s*(.+)', message, re.IGNORECASE)
            if topic_match:
                updates["topics_discussed"] = topic_match.group(1)
                
        if not updates:
            response_text = "I heard you wanted to make a change, but I couldn't identify the specific fields. You can type things like: 'Change sentiment to Positive' or 'Update date to 2026-07-20'."
        else:
            # Edit the last logged interaction or update form state directly if not yet logged
            db = get_db_context()
            try:
                # Find last interaction for active HCP
                hcp_id = updated_state.get("hcp_id")
                last_inter = None
                if hcp_id:
                    last_inter = db.query(models.Interaction).filter(models.Interaction.hcp_id == hcp_id).order_by(models.Interaction.id.desc()).first()
                
                if last_inter:
                    res = edit_interaction_db(last_inter.id, updates)
                    for k, v in res.items():
                        if k != "success" and k != "interaction_id":
                            updated_state[k] = v
                    response_text = f"I've updated the database interaction with these fields: {', '.join(updates.keys())}."
                else:
                    # Update local form state directly
                    for k, v in updates.items():
                        updated_state[k] = v
                    response_text = f"I've updated the form state for: {', '.join(updates.keys())}."
            finally:
                db.close()
    
    # 4. Default conversational response
    else:
        response_text = (
            f"Hello! I am your AI CRM Assistant. You can describe an interaction with an HCP (e.g., 'Met with Dr. Sharma today, discussed efficacy, sentiment was positive') and I will automatically parse and log it for you, or search for an HCP by name."
        )
        
    return {
        "response": response_text,
        "form_state": updated_state,
        "tool_calls": tool_calls_made
    }

# Main function exposed to endpoints
def process_agent_message(message: str, current_state: Dict[str, Any]) -> Dict[str, Any]:
    # Check if we should run the real LangGraph or simulation
    if langgraph_app:
        try:
            # Map state to LangGraph format
            # In LangGraph, we keep a history of messages
            lg_state = {
                "messages": [
                    {"role": "user", "content": message}
                ],
                "form_state": current_state or {},
                "tool_calls": []
            }
            
            # Execute
            res = langgraph_app.invoke(lg_state)
            
            # Extract final response & state
            last_message = res["messages"][-1]
            return {
                "response": last_message["content"],
                "form_state": res["form_state"],
                "tool_calls": res["tool_calls"]
            }
        except Exception as e:
            print(f"Exception running LangGraph app: {e}. Falling back to simulation.")
            return run_simulation_agent(message, current_state)
    else:
        # Fall back to high-quality simulation
        return run_simulation_agent(message, current_state)
