# Sports Ticketing Analytics Dashboard

Interactive web dashboard implementing all 8 OLAP operations using Streamlit.

## Features

### 8 OLAP Operations Implemented

1. **Roll-up (Time Hierarchy)** - Aggregate from daily to monthly to quarterly to yearly
2. **Drill-down (Venue Analysis)** - Navigate from league to venue details
3. **Slice (Regular Season Filter)** - Filter by single dimension
4. **Dice (Multi-dimensional Filter)** - Filter across multiple dimensions
5. **Pivot (Revenue Matrix)** - Rotate data cube (Teams x Quarters)
6. **Drill-across (Sales vs Attendance)** - Combine multiple fact tables
7. **Drill-through (Event Details)** - Navigate from summary to transaction level
8. **Ranking (Top Performers)** - Rank teams, venues, customers, events

### Interactive Features

- Real-time filtering and exploration
- Interactive charts with Plotly
- Drill-down navigation
- Export capabilities
- Responsive design

## Quick Start

### 1. Install Dependencies

```bash
cd dashboard
pip install -r requirements.txt
```

### 2. Update Database Password

Edit `app_enhanced.py` line 31 and update your PostgreSQL password:

```python
return create_engine('postgresql://postgres:YOUR_PASSWORD@localhost/sports_tickets_dw')
```

Change `YOUR_PASSWORD` to your actual PostgreSQL password.

### 3. Run Dashboard

```bash
streamlit run app_enhanced.py
```

