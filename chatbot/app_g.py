# To run this script:
# 1. Create a folder named 'templates' in the same directory as this file.
# 2. Save login_g.html and chatbot_g.html INSIDE the 'templates' folder.
# 3. Ensure you have Python and run 'pip install Flask requests'
# 4. Run 'python app_g.py' in your terminal.

import os
import json
import time
from flask import Flask, request, redirect, url_for, jsonify, render_template, make_response
import requests
import uuid # Used for simple session IDs

# --- Configuration and Mock State ---
APP_PORT = 5001

# >>>>> CRITICAL FIX: REPLACE THIS PLACEHOLDER KEY NOW <<<<<
# You MUST replace the value below with your actual Gemini API key.
GEMINI_API_KEY = "AIzaSyC4u9922kuuh8MhR69D9TVhG02PVTNg5go"  
GEMINI_MODEL_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-09-2025:generateContent"

# Simple server-side session/state management
USER_SESSIONS = {}
CHAT_MODE = 'AI'
CHAT_HISTORY = {} # Store history per user session

app = Flask(__name__)

# --- Utility Functions for Session Management ---

def get_session_id():
    """Retrieves or generates a session ID from cookies."""
    session_id = request.cookies.get('session_id')
    if not session_id:
        # Generate a new session ID if none exists
        session_id = str(uuid.uuid4())
    return session_id

def is_authenticated():
    """Checks if the current session is authenticated and retrieves the username."""
    session_id = request.cookies.get('session_id')
    username = USER_SESSIONS.get(session_id)
    return username is not None, username

# --- Routes ---

@app.route('/')
def index():
    """Default route redirects to the login page."""
    return redirect(url_for('login'))

@app.route('/login')
def login():
    """Serves the login page."""
    authenticated, _ = is_authenticated()
    if authenticated:
        return redirect(url_for('chatbot'))
       
    return render_template('login_g.html')

@app.route('/chatbot')
def chatbot():
    """Serves the chatbot page, requires authentication."""
    authenticated, username = is_authenticated()
    if not authenticated:
        # If not authenticated, redirect to login
        return redirect(url_for('login'))
       
    # Pass the username to the template
    return render_template('chatbot_g.html', username=username)

# --- API Endpoints ---

@app.route('/api/login', methods=['POST'])
def api_login():
    """Handles login authentication (Mock Dynamic)."""
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    # Mock dynamic login: Check if both fields are non-empty.
    if username and password:
        session_id = get_session_id()
        # Treat any non-empty credential set as a successful session
        USER_SESSIONS[session_id] = username
       
        response = jsonify({"success": True, "redirect": url_for('chatbot'), "username": username})
        # Set the session ID cookie on successful login
        response.set_cookie('session_id', session_id, max_age=3600, httponly=True)
       
        return response, 200
    else:
        # Failed login: Show error message
        return jsonify({"success": False, "message": "Username and password cannot be empty. Please enter your desired credentials."}), 401

@app.route('/api/logout', methods=['POST'])
def api_logout():
    """Handles user logout."""
    session_id = request.cookies.get('session_id')
    if session_id in USER_SESSIONS:
        del USER_SESSIONS[session_id]
       
    response = jsonify({"success": True, "redirect": url_for('login')})
    # Clear the session ID cookie
    response.set_cookie('session_id', '', expires=0, httponly=True)
    return response, 200

@app.route('/api/switch_mode', methods=['POST'])
def switch_mode():
    """Toggles the global chat mode between AI and HUMAN."""
    global CHAT_MODE
    if CHAT_MODE == 'AI':
        CHAT_MODE = 'HUMAN'
    else:
        CHAT_MODE = 'AI'
       
    # Clear history on mode switch (for simplicity)
    session_id = get_session_id()
    CHAT_HISTORY.pop(session_id, None)
   
    return jsonify({"new_mode": CHAT_MODE})

@app.route('/api/chat', methods=['POST'])
def api_chat():
    """Handles chat messages, either sending to Gemini or providing a mock human response."""
    global CHAT_MODE
    session_id = get_session_id()
    data = request.get_json()
    user_message = data.get('message', '').strip()

    if not user_message:
        return jsonify({"response": "Please enter a message."}), 400
       
    # ** API KEY ERROR CHECK **
    if GEMINI_API_KEY == "YOUR_GEMINI_API_KEY_HERE":
        # Handle case where AI key is missing/invalid
        response_text = "API Key Error: Please replace 'YOUR_GEMINI_API_KEY_HERE' in app_g.py with your valid Gemini API key to enable AI chat. In the meantime, I can only provide Human Mode responses."
        return jsonify({"response": response_text}), 500


    # Initialize chat history for the session if it doesn't exist
    if session_id not in CHAT_HISTORY:
        CHAT_HISTORY[session_id] = []

    # 1. Human Mode Mock Response
    if CHAT_MODE == 'HUMAN':
        response_text = f"Thank you for waiting, I'm the Human Agent. I see your request regarding: \"**{user_message}**\". How can I best address this for you?"
        return jsonify({"response": response_text})

    # 2. AI Mode (Gemini API Call Structure)
    try:
        # Add user message to session history
        CHAT_HISTORY[session_id].append({"role": "user", "parts": [{"text": user_message}]})

        # --- Gemini API Request Payload ---
        headers = {
            'Content-Type': 'application/json',
        }
       
        payload = {
            "contents": CHAT_HISTORY[session_id], # Send only this session's history
            "tools": [{"google_search": {} }],  # Enable Search Grounding
            "systemInstruction": {
                "parts": [{"text": "You are a professional, friendly, and resourceful support agent powered by Gemini. Provide concise, helpful answers. You have access to real-time information."}]
            },
        }

        # --- API Call Execution ---
        response = requests.post(f"{GEMINI_MODEL_URL}?key={GEMINI_API_KEY}", headers=headers, data=json.dumps(payload))
        response.raise_for_status() # This raises an HTTPError for 4xx/5xx status codes
       
        # --- Process Response ---
        result = response.json()
       
        if result.get('candidates'):
            # Extract text from the response
            gemini_text = result['candidates'][0]['content']['parts'][0]['text']
           
            # Update history with the model's response
            CHAT_HISTORY[session_id].append({"role": "model", "parts": [{"text": gemini_text}]})
           
            return jsonify({"response": gemini_text})
       
        return jsonify({"response": "AI Error: Could not generate a response from the model. Check the API key and console logs."}), 500

    except requests.exceptions.HTTPError as e:
        # Catch specific HTTP errors (like the 400 you saw)
        print(f"API HTTP Error: {e}")
        return jsonify({"response": f"API Error: HTTP status {e.response.status_code}. Details: Please check your API key validity."}), 503
    except requests.exceptions.RequestException as e:
        print(f"API Request Error: {e}")
        return jsonify({"response": f"API Error: Failed to contact the Gemini service. Details: {e}"}), 503
    except Exception as e:
        print(f"Unexpected Chat Error: {e}")
        return jsonify({"response": f"Unexpected error occurred: {e}"}), 500

# --- Server Start ---

if __name__ == '__main__':
    if GEMINI_API_KEY == "YOUR_GEMINI_API_KEY_HERE":
        print("!!! WARNING: You MUST replace 'YOUR_GEMINI_API_KEY_HERE' in app_g.py with your real key for AI chat to work. !!!")
       
    print("-" * 50)
    print(f"🚀 Flask Server running on: http://127.0.0.1:{APP_PORT}")
    print("Login is now mock-dynamic: Any non-empty username/password will work.")
    print("-" * 50)
   
    app.run(port=APP_PORT, debug=True, use_reloader=False)
