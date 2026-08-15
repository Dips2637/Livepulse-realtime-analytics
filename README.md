# 📡 LivePulse — Real-Time Multi-Source Analytics Dashboard

> A real-time multi-source analytics platform that collects, stores, analyzes, and visualizes live data from external APIs.

## 🚀 Overview

**LivePulse** is a real-time analytics dashboard built with Python and Streamlit. It integrates multiple live data sources into a single interactive platform.

The project combines:

* ₿ Cryptocurrency Market Data
* 🌤 Weather Data
* 🌫 Air Quality Data
* 🗄️ SQLite Database
* 📊 Data Analytics
* 📈 Interactive Visualizations
* 🔄 Automated Data Collection
* ⚡ Automatic Dashboard Refresh

The goal is to demonstrate how **API integration, automation, database management, analytics, and visualization** can work together in one end-to-end data platform.

---

## 🎯 Problem Statement

Traditional analytics dashboards often rely on static datasets and manual updates.

**LivePulse solves this by creating an automated pipeline that continuously collects fresh data from external APIs, stores it in a database, processes it, and presents the results through an interactive dashboard.**

```text
External APIs
      ↓
Data Collection
      ↓
Data Validation
      ↓
SQLite Database
      ↓
Analytics Layer
      ↓
Interactive Dashboard
      ↓
Automatic Refresh
```

---

## ✨ Key Features

### ₿ Cryptocurrency Market

LivePulse monitors major cryptocurrencies:

* Bitcoin (BTC)
* Ethereum (ETH)
* Solana (SOL)
* Binance Coin (BNB)

The dashboard provides:

* Current price
* 24-hour price change
* Historical price trends
* Market performance
* Interactive charts

---

### 🌤 Weather Monitoring

The Weather module provides real-time environmental information for **Pimpri-Chinchwad, Maharashtra**.

Metrics include:

* 🌡 Temperature
* 💧 Humidity
* 💨 Wind Speed
* 🌤 Weather Conditions

---

### 🌫 Air Quality Monitoring

The Air Quality module provides environmental analytics including:

* AQI
* PM2.5
* PM10
* Air-quality trends

---

## 🔄 Automated Data Pipeline

LivePulse automatically collects data from multiple APIs and stores the results in SQLite.

```text
             ┌──────────────────┐
             │   External APIs   │
             └────────┬─────────┘
                      │
       ┌──────────────┼──────────────┐
       ↓              ↓              ↓
   Crypto API     Weather API      AQI API
       │              │              │
       └──────────────┼──────────────┘
                      ↓
             ┌──────────────────┐
             │  Data Collector  │
             └────────┬─────────┘
                      ↓
             ┌──────────────────┐
             │  SQLite Database │
             └────────┬─────────┘
                      ↓
             ┌──────────────────┐
             │ Analytics Layer  │
             └────────┬─────────┘
                      ↓
             ┌──────────────────┐
             │  Streamlit UI    │
             └──────────────────┘
```

---

## ⚡ Automatic Refresh

The dashboard supports automatic refresh to keep displayed information up to date.

The application is designed around a **60-second refresh cycle**.

```text
Fresh API Data
      ↓
Database Update
      ↓
Analytics Update
      ↓
Dashboard Refresh
```

---

## 🗄️ Database

LivePulse uses **SQLite** for local data persistence.

The database stores information such as:

```text
Timestamp
Source
Entity
Metric
Value
Additional Data
```

This allows the application to maintain historical records and generate trend visualizations instead of displaying only the latest API response.

---

## 📊 Analytics & Visualization

LivePulse converts raw API data into meaningful analytical views.

### Cryptocurrency Analytics

* Price monitoring
* 24-hour performance
* Historical price trends
* Comparative market analysis

### Environmental Analytics

* Temperature trends
* Humidity trends
* Wind-speed trends
* AQI trends
* PM2.5 trends
* PM10 trends

### Visualization

Interactive charts are created using **Plotly**.

---

## 🎨 Dashboard

The LivePulse interface is designed as a modern dark-themed analytics dashboard.

### Dashboard includes:

* Real-time KPI cards
* Cryptocurrency market cards
* Interactive market charts
* Weather overview
* Air quality overview
* Environmental trends
* API status
* Database status
* Scheduler status
* Auto-refresh indicator
* Alerts and system monitoring

---

## 🧩 Project Architecture

```text
LivePulse/
│
├── app.py
│
├── livepulse_core/
│   ├── __init__.py
│   ├── api.py
│   ├── collector.py
│   ├── config.py
│   ├── db.py
│   └── scheduler.py
│
├── data/
│   └── livepulse.db
│
├── requirements.txt
├── .gitignore
└── README.md
```

---

## 📁 Project Components

| Component          | Description                          |
| ------------------ | ------------------------------------ |
| `app.py`           | Main Streamlit dashboard             |
| `api.py`           | API integration functionality        |
| `collector.py`     | Data collection and processing       |
| `config.py`        | Application configuration            |
| `db.py`            | SQLite database operations           |
| `scheduler.py`     | Scheduled background data collection |
| `requirements.txt` | Python dependencies                  |
| `README.md`        | Project documentation                |

---

## 🛠️ Technology Stack

### Programming Language

* Python

### Dashboard

* Streamlit

### Data Processing

* Pandas

### Visualization

* Plotly

### Database

* SQLite

### APIs

* Cryptocurrency API
* Open-Meteo Weather API
* Open-Meteo Air Quality API

### Automation

* Python Scheduler
* Streamlit Auto Refresh

---

## ⚙️ Installation

### 1. Clone the Repository

```bash
git clone https://github.com/Dips2637/Livepulse-realtime-analytics.git
```

```bash
cd Livepulse-realtime-analytics
```

### 2. Create Virtual Environment

```bash
python -m venv .venv
```

### 3. Activate Virtual Environment

#### Windows

```powershell
.venv\Scripts\activate
```

### 4. Install Dependencies

```powershell
pip install -r requirements.txt
```

---

## ▶️ Run the Dashboard

Start the Streamlit application:

```powershell
streamlit run app.py
```

Then open:

```text
http://localhost:8501
```

---

## 🔄 Run the Scheduler

For background data collection:

```powershell
python -m livepulse_core.scheduler
```

---

## 🔐 Security

Sensitive information such as API keys should **never be hard-coded** into the source code.

Use environment variables through a `.env` file.

Example:

```env
API_KEY=your_api_key_here
```

The `.env` file should remain excluded from GitHub.

---

## 📌 Recommended `.gitignore`

```gitignore
.venv/
__pycache__/
.env
*.db
*.sqlite
*.sqlite3
```

---

## 📈 Dashboard Modules

```text
LivePulse
│
├── Overview
│   ├── Cryptocurrency KPIs
│   ├── Market Performance
│   ├── Weather Overview
│   ├── Air Quality Overview
│   └── System Status
│
├── Crypto Market
│   ├── Bitcoin
│   ├── Ethereum
│   ├── Solana
│   └── Binance Coin
│
├── Market Trends
│   └── Historical Crypto Trends
│
├── Weather
│   ├── Temperature
│   ├── Humidity
│   └── Wind Speed
│
├── Air Quality
│   ├── AQI
│   ├── PM2.5
│   └── PM10
│
├── Alerts
│   └── Data & API Status
│
└── System Status
    ├── APIs
    ├── Database
    ├── Scheduler
    └── Auto Refresh
```

---

## 🎓 Skills Demonstrated

This project demonstrates practical implementation of:

* Python
* API Integration
* REST API Data Collection
* Data Processing
* Pandas
* SQLite
* Database Management
* Automation
* Scheduling
* Streamlit
* Plotly
* Data Visualization
* Dashboard Development
* Real-Time Analytics
* System Monitoring

---

## 🚀 Future Enhancements

* [ ] Cloud deployment
* [ ] PostgreSQL integration
* [ ] User authentication
* [ ] Email and notification alerts
* [ ] Advanced market sentiment analysis
* [ ] Configurable locations
* [ ] Historical data export
* [ ] Machine-learning-based forecasting
* [ ] Anomaly detection
* [ ] Docker deployment
* [ ] Production monitoring

---

## ⭐ Project Highlights

```text
✔ Real-Time API Integration
✔ Automated Data Collection
✔ SQLite Data Persistence
✔ Multi-Source Analytics
✔ Interactive Plotly Charts
✔ Streamlit Dashboard
✔ Automatic Refresh
✔ Historical Trend Analysis
✔ API Monitoring
✔ Database Monitoring
✔ Modern Analytics UI
```

---

## 👩‍💻 Author

**Dipali Rasal**

**AI & Data Science**

### LivePulse

**Real-Time Multi-Source Analytics Dashboard**
