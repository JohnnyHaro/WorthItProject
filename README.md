# Welcome to WorthIt - Is this purchase really WorthIt? 

WorthIt is a CPSC 362 web app that helps you see how a potential purchase affects your checking balance, monthly budget, and an optional savings goal. It runs locally with sample demo data—you can run checks as a guest or create a local account to save and reload a financial profile.


## Getting started !!

Accept the GitHub invitation for this private repository, then clone WorthIt with GitHub Desktop or in a terminal:


git clone [https://github.com/JohnnyHaro/WorthIt-Simplified.git](https://github.com/JohnnyHaro/WorthIt-Simplified.git)
cd WorthIt

## MacOS
Check your Python version (python3 --version or python3.12 --version).

### In the first terminal, start FastAPI:
Run:
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8000

### In a second terminal, start React through Vite:
Run:
cd frontend
npm ci
npm run dev

### Start Ollama:
In its own terminal run:

ollama serve

### Start the React Frontend
Navigate to the frontend folder inside your project:

cd ~/WorthIt-Simplified/frontend

### Start the Vite dev server:
npm run dev

### Open and Test the App

Open http://127.0.0.1:5173/ in your browser.

## Windows PowerShell
Check py -3.12 --version before starting. Python on Windows

### In the first terminal, start FastAPI:
Run:
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000

### In a second terminal, start React through Vite:
Run:
cd frontend
npm.cmd ci
npm.cmd run dev





