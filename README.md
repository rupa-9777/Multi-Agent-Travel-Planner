# Multi-Agent Travel Planner

An AI-powered travel planning web application built with **Streamlit**, **Google Gemini**, and **SerpAPI** that generates balanced, budget-conscious, and locally optimized day-by-day itineraries.

## Features

- **Multi-Agent Architecture:** Coordinates specialized nodes for trip planning, flight/stay lookup, budget tracking, activity curation, and Markdown itinerary compilation.
- **Real-Time Place Data (SerpAPI):** Fetches live flights, hotels, and local attractions with GPS coordinates and popularity ratings.
- **GPS-Based Meal Pairing:** Uses Haversine distance calculations to pair nearby **Breakfast**, **Lunch**, and **Dinner** spots with each **Morning**, **Afternoon**, and **Evening** activity.
- **LLM-Curated Itineraries (Google Gemini):** Powered by `gemini-3.5-flash-lite` to filter out irrelevant locations (such as supermarkets or junctions), fix unrealistic ticket/meal pricing in INR (`₹`), and keep every day balanced.
- **Budget Control:** Tracks allocated vs. actual spend across flights, stays, and activities, with smart fallback handling when budgets are tight.
- **Exportable Plans:** Download the generated day-by-day itinerary as a `.md` file.

## Tech Stack

- **Frontend / App:** Streamlit
- **AI / Curation:** Google Gemini (`google-genai`, `gemini-3.5-flash-lite`)
- **Search & Maps Data:** SerpAPI (Google Flights, Google Hotels, Google Maps)
- **Language:** Python 3.10+

## Project Structure

```text
multi-agent-travel-planner/
├── app.py                        # Streamlit web interface
├── requirements.txt              # Python dependencies
├── .gitignore                    # Excludes .env, venv, and cache files
└── src/
    ├── graph.py                  # Multi-agent workflow graph
    ├── state.py                  # Shared TripState schema
    ├── agents/
    │   ├── orchestrator.py       # Coordinates agent execution
    │   ├── stay_agent.py         # Hotel/accommodation selection
    │   ├── activities_agent.py   # Gemini curation + budget-aware scheduling
    │   └── compiler.py           # Chronological Markdown itinerary compiler
    └── tools/
        └── serpapi_tools.py      # SerpAPI wrappers & GPS distance pairing
```

## Getting Started

### 1. Clone the Repository

```bash
git clone https://github.com/rupa-9777/Multi-Agent-Travel-Planner.git
cd Multi-Agent-Travel-Planner
```

### 2. Create a Virtual Environment & Install Dependencies

```bash
python -m venv venv
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Configure Environment Variables

Create a `.env` file in the root directory and add your API keys:

```env
GEMINI_API_KEY=your_gemini_api_key_here
SERPAPI_KEY=your_serpapi_key_here
USE_MOCK_DATA=false
```

- Get a Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey).
- Get a SerpAPI key from [SerpAPI](https://serpapi.com/).
- Set `USE_MOCK_DATA=true` if you want to run the app with sample data without calling live APIs.

### 4. Run the App

```bash
streamlit run app.py
```

The app will open in your browser at `http://localhost:8501`.

## Deployment (Streamlit Community Cloud)

1. Push your repository to GitHub (ensure `.env` is in `.gitignore`).
2. Visit [share.streamlit.io](https://share.streamlit.io) and connect your GitHub repository.
3. Set the main file path to `app.py`.
4. Under **Advanced settings → Secrets**, add:
   ```toml
   GEMINI_API_KEY = "your_gemini_api_key_here"
   SERPAPI_KEY = "your_serpapi_key_here"
   USE_MOCK_DATA = "false"
   ```
5. Click **Deploy**.

## License

This project is open source and available for personal and educational use.