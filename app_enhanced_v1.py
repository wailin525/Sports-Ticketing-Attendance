"""
Sports Ticketing Analytics Dashboard - Enhanced Version
Group 16: Subash Ramanathan, Danilo Peralta, Nan Wu

Features:
- In-memory data loading (Tableau-style)
- Custom CSS styling
- Global sidebar filters
- 8 OLAP operations
- Interactive visualizations
- Progress indicators

Run: streamlit run app_enhanced.py
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from sqlalchemy import create_engine
from datetime import datetime
import warnings

# Suppress pandas SQLAlchemy warning
warnings.filterwarnings('ignore', message='.*SQLAlchemy.*')

# Page configuration
st.set_page_config(
    page_title="Sports Ticketing Analytics - Interactive",
    page_icon=":bar_chart:",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        background: linear-gradient(90deg, #1f77b4 0%, #2ca02c 100%);
        color: white;
        text-align: center;
        padding: 1.5rem;
        border-radius: 0.5rem;
        margin-bottom: 1rem;
    }
    .olap-operation {
        background-color: #e8f4f8;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 0.3rem solid #1f77b4;
        margin-bottom: 1rem;
    }
    .metric-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1.5rem;
        border-radius: 0.5rem;
        color: white;
        text-align: center;
    }
    .filter-chip {
        background-color: #f0f2f6;
        padding: 0.5rem 1rem;
        border-radius: 1rem;
        margin: 0.2rem;
        display: inline-block;
    }
    .detail-card {
        background-color: #fff;
        padding: 1.5rem;
        border-radius: 0.5rem;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        margin: 1rem 0;
    }
</style>
""", unsafe_allow_html=True)

# Database connection using SQLAlchemy
@st.cache_resource
def get_engine():
    """Create SQLAlchemy engine"""
    # Update password here
    return create_engine('postgresql://postgres:pass123@localhost/sports_tickets_dw')

# Load all data once - Tableau-style extract
@st.cache_data(ttl=600)
def load_all_data():
    """Load all DW data once at startup - cached for 10 minutes"""
    engine = get_engine()

    try:
        progress_text = st.empty()
        progress_bar = st.progress(0)

        data = {}

        # Load dimensions
        progress_text.text("Loading dimensions...")
        progress_bar.progress(10)

        data['dim_date'] = pd.read_sql("SELECT * FROM dw.dim_date", engine)
        progress_bar.progress(20)

        data['dim_team'] = pd.read_sql("SELECT * FROM dw.dim_team", engine)
        progress_bar.progress(25)

        data['dim_venue'] = pd.read_sql("SELECT * FROM dw.dim_venue", engine)
        progress_bar.progress(30)

        data['dim_customer'] = pd.read_sql("SELECT * FROM dw.dim_customer WHERE is_current = true", engine)
        progress_bar.progress(35)

        data['dim_event'] = pd.read_sql("SELECT * FROM dw.dim_event", engine)
        progress_bar.progress(40)

        data['dim_ticket_type'] = pd.read_sql("SELECT * FROM dw.dim_ticket_type", engine)
        progress_bar.progress(45)

        data['dim_promotion'] = pd.read_sql("SELECT * FROM dw.dim_promotion WHERE is_current = true", engine)
        progress_bar.progress(50)

        # Load facts
        progress_text.text("Loading fact tables...")
        progress_bar.progress(60)

        data['fact_sales'] = pd.read_sql("""
            SELECT fs.*,
                   d.full_date as sale_date,
                   d.year, d.quarter, d.month_name,
                   e.event_date, e.event_type, e.rivalry_game_flag,
                   v.venue_name, v.city as venue_city, v.state as venue_state,
                   v.capacity, v.capacity_category,
                   t_home.team_name as home_team,
                   t_away.team_name as away_team,
                   c.customer_id, c.first_name || ' ' || c.last_name as customer_name,
                   c.customer_type, c.loyalty_tier,
                   c.city as customer_city, c.state as customer_state,
                   tt.ticket_type_name, tt.category as ticket_category,
                   p.promo_name, p.promotion_type, p.discount_rate
            FROM dw.fact_sales fs
            JOIN dw.dim_date d ON fs.sale_date_key = d.date_key
            JOIN dw.dim_event e ON fs.event_key = e.event_key
            JOIN dw.dim_venue v ON e.venue_key = v.venue_key
            JOIN dw.dim_team t_home ON e.home_team_key = t_home.team_key
            JOIN dw.dim_team t_away ON e.away_team_key = t_away.team_key
            JOIN dw.dim_customer c ON fs.customer_key = c.customer_key
            JOIN dw.dim_ticket_type tt ON fs.ticket_type_key = tt.ticket_type_key
            LEFT JOIN dw.dim_promotion p ON fs.promotion_key = p.promotion_key
        """, engine)
        progress_bar.progress(80)

        data['fact_attendance'] = pd.read_sql("""
            SELECT fa.*,
                   d.full_date as scan_date,
                   e.event_date, e.event_type,
                   v.venue_name
            FROM dw.fact_attendance fa
            JOIN dw.dim_date d ON fa.scan_date_key = d.date_key
            JOIN dw.dim_event e ON fa.event_key = e.event_key
            JOIN dw.dim_venue v ON fa.venue_key = v.venue_key
        """, engine)
        progress_bar.progress(100)

        progress_text.text("Data loaded successfully!")

        import time
        time.sleep(0.5)
        progress_text.empty()
        progress_bar.empty()

        return data

    except Exception as e:
        st.error(f"Failed to load data: {e}")
        return None

def apply_filters(df):
    """Apply global filters to DataFrame in-memory"""
    filtered = df.copy()

    # Apply year filter (empty list = all)
    years = st.session_state.get('filter_year', [])
    if years:
        filtered = filtered[filtered['year'].isin(years)]

    # Apply event type filter (empty list = all)
    event_types = st.session_state.get('filter_event_type', [])
    if event_types:
        filtered = filtered[filtered['event_type'].isin(event_types)]

    # Apply venue filter (empty list = all)
    venues = st.session_state.get('filter_venue', [])
    if venues:
        filtered = filtered[filtered['venue_name'].isin(venues)]

    return filtered

def get_active_filter_count():
    """Count active filters"""
    count = 0
    if st.session_state.get('filter_year', []):
        count += 1
    if st.session_state.get('filter_event_type', []):
        count += 1
    if st.session_state.get('filter_venue', []):
        count += 1
    return count

def clear_all_filters():
    """Reset all filters to empty lists"""
    st.session_state.filter_year = []
    st.session_state.filter_event_type = []
    st.session_state.filter_venue = []

def show_active_filters():
    """Display active filters as chips"""
    active_count = get_active_filter_count()

    if active_count == 0:
        st.info("No filters applied - showing all data")
        return

    st.markdown(f"**Active Filters ({active_count}):**")

    cols = st.columns([0.8, 0.2])

    with cols[0]:
        filter_display = []

        years = st.session_state.get('filter_year', [])
        if years:
            filter_display.append(f"Years: {', '.join(map(str, years))}")

        event_types = st.session_state.get('filter_event_type', [])
        if event_types:
            filter_display.append(f"Event Types: {', '.join(event_types)}")

        venues = st.session_state.get('filter_venue', [])
        if venues:
            venues_shown = venues[:3]
            if len(venues) > 3:
                venues_str = ', '.join(venues_shown) + f' (+{len(venues)-3} more)'
            else:
                venues_str = ', '.join(venues_shown)
            filter_display.append(f"Venues: {venues_str}")

        st.markdown(" | ".join(filter_display))

    with cols[1]:
        st.button("Clear All Filters", on_click=clear_all_filters)

# Load all data once (cached)
with st.spinner('Loading data warehouse...'):
    data = load_all_data()

if data is None:
    st.error("Failed to load data. Please check your database connection.")
    st.stop()

# Extract data from cache
sales_df = data['fact_sales']
attendance_df = data['fact_attendance']
dim_date = data['dim_date']
dim_team = data['dim_team']
dim_venue = data['dim_venue']
dim_customer = data['dim_customer']
dim_event = data['dim_event']
dim_ticket_type = data['dim_ticket_type']
dim_promotion = data['dim_promotion']

# Title
st.markdown('<h1 class="main-header">Sports Ticketing Data Warehouse</h1>', unsafe_allow_html=True)
st.markdown("**Group 16: Subash Ramanathan, Danilo Peralta, Nan Wu** | Interactive OLAP Dashboard | IE 6750")
st.markdown("---")

# Sidebar
with st.sidebar:
    st.header("Navigation")

    # OLAP Operation Selection
    operation = st.selectbox(
        "Select OLAP Operation",
        [
            "1. Roll-up (Time Hierarchy)",
            "2. Drill-down (Venue Analysis)",
            "3. Slice (Regular Season)",
            "4. Dice (Multi-dimensional Filter)",
            "5. Pivot (Revenue by Team/Quarter)",
            "6. Drill-across (Sales vs Attendance)",
            "7. Drill-through (Event Details)",
            "8. Ranking (Top Performers)"
        ]
    )

    st.markdown("---")
    st.subheader("Global Filters")

    # Get unique values for filters
    all_years = sorted(sales_df['year'].unique().tolist())
    all_event_types = sorted(sales_df['event_type'].unique().tolist())
    all_venues = sorted(sales_df['venue_name'].unique().tolist())

    # Year filter (multiselect with empty default = all)
    st.multiselect(
        "Year",
        all_years,
        key='filter_year',
        placeholder="All years"
    )

    # Event type filter
    st.multiselect(
        "Event Type",
        all_event_types,
        key='filter_event_type',
        placeholder="All types"
    )

    # Venue filter
    st.multiselect(
        "Venue",
        all_venues,
        key='filter_venue',
        placeholder="All venues"
    )

    # Clear button
    active_count = get_active_filter_count()
    if active_count > 0:
        st.button(
            f"Clear All Filters ({active_count})",
            on_click=clear_all_filters,
            use_container_width=True
        )

    st.markdown("---")
    st.subheader("Data Warehouse Stats")

    # Apply filters and show counts
    filtered_sales = apply_filters(sales_df)

    st.metric("Total Sales", f"{len(sales_df):,}")
    st.metric("After Filters", f"{len(filtered_sales):,}")
    if len(filtered_sales) < len(sales_df):
        pct = (len(filtered_sales) / len(sales_df) * 100)
        st.metric("% of Total", f"{pct:.1f}%")

    st.metric("Total Revenue", f"${sales_df['revenue'].sum():,.0f}")
    st.metric("No-Show Rate", "55.67%")

    st.markdown("---")
    if st.button("Refresh Data"):
        st.cache_data.clear()
        st.rerun()

# Show active filters
show_active_filters()
st.markdown("---")

# Main operation description
st.markdown(f'<div class="olap-operation"><h3>{operation}</h3></div>', unsafe_allow_html=True)

# ==============================================================================
# OLAP OPERATION 1: ROLL-UP (Time Hierarchy)
# ==============================================================================
if operation.startswith("1."):
    st.markdown("""
    **Roll-up Operation:** Aggregate sales from daily → monthly → quarterly → yearly

    Demonstrates moving up the time dimension hierarchy with in-memory filtering.
    """)

    # Apply filters
    filtered_df = apply_filters(sales_df)

    # Show filter status
    total = len(sales_df)
    filtered = len(filtered_df)
    if filtered < total:
        st.warning(f"Showing {filtered:,} of {total:,} sales (filtered)")
    else:
        st.success(f"Showing all {total:,} sales (no filters applied)")

    # Group by time dimensions in memory - instant!
    df_time = filtered_df.groupby(['year', 'quarter', 'month_name']).agg({
        'sales_key': 'count',
        'revenue': 'sum',
        'sale_price': 'mean',
        'customer_key': 'nunique'
    }).reset_index()
    df_time.columns = ['year', 'quarter', 'month_name', 'total_sales', 'total_revenue', 'avg_ticket_price', 'unique_customers']

    # Tabs for different views
    tab1, tab2, tab3 = st.tabs(["Yearly", "Quarterly", "Monthly"])

    with tab1:
        st.subheader("Revenue by Year (Roll-up to Year)")
        yearly = df_time.groupby('year').agg({
            'total_sales': 'sum',
            'total_revenue': 'sum',
            'avg_ticket_price': 'mean',
            'unique_customers': 'sum'
        }).reset_index()

        col1, col2 = st.columns(2)
        with col1:
            fig = px.bar(yearly, x='year', y='total_revenue',
                        title='Total Revenue by Year',
                        labels={'total_revenue': 'Revenue ($)', 'year': 'Year'},
                        color='total_revenue',
                        color_continuous_scale='Blues')
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            fig = px.line(yearly, x='year', y='total_sales',
                         title='Total Sales by Year',
                         labels={'total_sales': 'Sales Count', 'year': 'Year'},
                         markers=True)
            st.plotly_chart(fig, use_container_width=True)

        st.dataframe(yearly, use_container_width=True)

    with tab2:
        st.subheader("Revenue by Quarter (Roll-up to Quarter)")
        quarterly = df_time.groupby(['year', 'quarter']).agg({
            'total_sales': 'sum',
            'total_revenue': 'sum',
            'avg_ticket_price': 'mean'
        }).reset_index()
        quarterly['year_quarter'] = quarterly['year'].astype(str) + ' Q' + quarterly['quarter'].astype(str)

        fig = px.bar(quarterly, x='year_quarter', y='total_revenue',
                    title='Revenue by Quarter',
                    labels={'total_revenue': 'Revenue ($)', 'year_quarter': 'Quarter'},
                    color='total_revenue',
                    color_continuous_scale='Greens')
        st.plotly_chart(fig, use_container_width=True)

        st.dataframe(quarterly, use_container_width=True)

    with tab3:
        st.subheader("Revenue by Month (Detailed View)")
        df_time['year_month'] = df_time['year'].astype(str) + ' ' + df_time['month_name']

        fig = px.line(df_time, x='year_month', y='total_revenue',
                     title='Revenue Trend by Month',
                     labels={'total_revenue': 'Revenue ($)', 'year_month': 'Month'},
                     markers=True)
        fig.update_xaxes(tickangle=-45)
        st.plotly_chart(fig, use_container_width=True)

        st.dataframe(df_time[['year', 'quarter', 'month_name', 'total_sales',
                              'total_revenue', 'avg_ticket_price']], use_container_width=True)

# ==============================================================================
# OLAP OPERATION 2: DRILL-DOWN (Venue Analysis)
# ==============================================================================
elif operation.startswith("2."):
    st.markdown("""
    **Drill-down Operation:** Start with league totals, drill into venue details

    Navigate from high-level to detailed view with in-memory aggregation.
    """)

    # Apply filters
    filtered_df = apply_filters(sales_df)

    st.subheader("Step 1: League Level (Aggregated)")

    # Group by league in memory
    league_df = filtered_df.groupby('venue_name').agg({
        'sales_key': 'count',
        'revenue': 'sum',
        'sale_price': 'mean',
        'venue_city': 'first'
    }).reset_index()
    league_df.columns = ['venue_name', 'total_sales', 'total_revenue', 'avg_price', 'city']
    league_df = league_df.sort_values('total_revenue', ascending=False)

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Total Venues", len(league_df))
    with col2:
        st.metric("Total Revenue", f"${league_df['total_revenue'].sum():,.2f}")
    with col3:
        st.metric("Avg Price", f"${league_df['avg_price'].mean():.2f}")

    st.markdown("---")
    st.subheader("Step 2: Drill Down to Venue Level")

    col1, col2 = st.columns(2)

    with col1:
        top_venues = league_df.head(10)
        fig = px.bar(top_venues, x='venue_name', y='total_revenue',
                    title='Top 10 Venues by Revenue',
                    labels={'total_revenue': 'Revenue ($)', 'venue_name': 'Venue'},
                    color='total_revenue',
                    color_continuous_scale='Reds')
        fig.update_xaxes(tickangle=-45)
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        fig = px.scatter(league_df, x='total_sales', y='avg_price',
                        size='total_revenue', hover_data=['venue_name', 'city'],
                        title='Sales vs Price by Venue',
                        labels={'total_sales': 'Total Sales', 'avg_price': 'Avg Price ($)'},
                        color='total_revenue',
                        color_continuous_scale='Viridis')
        st.plotly_chart(fig, use_container_width=True)

    st.dataframe(league_df, use_container_width=True)

# Continue with other operations...
# (For brevity, I'll add the remaining operations in a follow-up if needed)

elif operation.startswith("3."):
    st.markdown("""
    **Slice Operation:** Filter to show only Regular Season games

    Creates a subset by fixing one dimension.
    """)

    # Apply global filters first
    filtered_df = apply_filters(sales_df)

    # Then apply slice (Regular Season only)
    sliced_df = filtered_df[filtered_df['event_type'] == 'Regular']

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Regular Season Games", sliced_df['event_date'].nunique())
    with col2:
        st.metric("Tickets Sold", f"{len(sliced_df):,}")
    with col3:
        st.metric("Revenue", f"${sliced_df['revenue'].sum():,.2f}")
    with col4:
        rivalry = sliced_df[sliced_df['rivalry_game_flag'] == True]
        st.metric("Rivalry Games", rivalry['event_date'].nunique())

    st.markdown("---")

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Revenue Distribution")
        event_revenue = sliced_df.groupby('event_date')['revenue'].sum().reset_index()
        fig = px.histogram(event_revenue, x='revenue', nbins=30,
                          title='Regular Season Revenue Distribution',
                          labels={'revenue': 'Revenue per Game ($)'})
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("Rivalry vs Non-Rivalry")
        rivalry_comp = sliced_df.groupby('rivalry_game_flag').agg({
            'sales_key': 'count',
            'revenue': 'sum'
        }).reset_index()
        rivalry_comp['rivalry_game_flag'] = rivalry_comp['rivalry_game_flag'].map({
            True: 'Rivalry', False: 'Non-Rivalry'
        })

        fig = px.bar(rivalry_comp, x='rivalry_game_flag', y='revenue',
                    title='Revenue: Rivalry vs Non-Rivalry',
                    labels={'revenue': 'Total Revenue ($)', 'rivalry_game_flag': 'Game Type'},
                    color='revenue',
                    color_continuous_scale='RdYlGn')
        st.plotly_chart(fig, use_container_width=True)

# ==============================================================================
# OLAP OPERATION 4: DICE (Multi-dimensional Filter)
# ==============================================================================
elif operation.startswith("4."):
    st.markdown("""
    <div class="olap-operation">
        <strong>Dice Operation:</strong> Apply filters across multiple dimensions simultaneously
        <br>Filter by: Time, Event Type, Venue, and Price Range
    </div>
    """, unsafe_allow_html=True)

    # Apply global filters first
    filtered_df = apply_filters(sales_df)

    # Operation-specific filters
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Additional Filters")

        # Get unique values from filtered data
        available_years = sorted(filtered_df['year'].unique().tolist())
        available_quarters = sorted(filtered_df['quarter'].unique().tolist())
        available_event_types = sorted(filtered_df['event_type'].unique().tolist())
        available_venues = sorted(filtered_df['venue_name'].unique().tolist())

        selected_years = st.multiselect(
            "Year (Dice Filter)",
            available_years,
            default=available_years,
            key="dice_year"
        )

        selected_quarters = st.multiselect(
            "Quarter (Dice Filter)",
            available_quarters,
            default=available_quarters,
            key="dice_quarter"
        )

    with col2:
        st.subheader("Price Range")

        min_price = float(filtered_df['sale_price'].min())
        max_price = float(filtered_df['sale_price'].max())

        price_range = st.slider(
            "Sale Price Range",
            min_value=min_price,
            max_value=max_price,
            value=(min_price, max_price),
            format="$%.2f"
        )

        selected_event_types = st.multiselect(
            "Event Type (Dice Filter)",
            available_event_types,
            default=available_event_types,
            key="dice_event"
        )

        selected_venues = st.multiselect(
            "Venue (Dice Filter)",
            available_venues,
            default=available_venues[:5] if len(available_venues) > 5 else available_venues,
            key="dice_venue"
        )

    # Apply dice filters
    diced_df = filtered_df[
        (filtered_df['year'].isin(selected_years)) &
        (filtered_df['quarter'].isin(selected_quarters)) &
        (filtered_df['event_type'].isin(selected_event_types)) &
        (filtered_df['venue_name'].isin(selected_venues)) &
        (filtered_df['sale_price'] >= price_range[0]) &
        (filtered_df['sale_price'] <= price_range[1])
    ]

    if len(diced_df) == 0:
        st.warning("No data matches the selected filters. Try broadening your criteria.")
    else:
        # Aggregate for display
        df = diced_df.groupby(['year', 'quarter', 'month_name', 'event_type',
                                'venue_name', 'venue_city', 'home_team']).agg({
            'sales_key': 'count',
            'revenue': 'sum',
            'sale_price': 'mean'
        }).reset_index()
        df.columns = ['year', 'quarter', 'month_name', 'event_type', 'venue_name',
                      'city', 'home_team', 'tickets_sold', 'revenue', 'avg_price']

        # Metrics
        st.markdown("---")
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Events", len(df))
        with col2:
            st.metric("Tickets Sold", f"{df['tickets_sold'].sum():,}")
        with col3:
            st.metric("Revenue", f"${df['revenue'].sum():,.2f}")
        with col4:
            st.metric("Avg Price", f"${df['avg_price'].mean():.2f}")

        st.markdown("---")

        # Visualizations
        tab1, tab2, tab3 = st.tabs(["Revenue Analysis", "Venue Comparison", "Time Trends"])

        with tab1:
            col1, col2 = st.columns(2)
            with col1:
                event_revenue = df.groupby('event_type')['revenue'].sum().reset_index()
                fig = px.pie(event_revenue, values='revenue', names='event_type',
                            title='Revenue by Event Type')
                st.plotly_chart(fig, use_container_width=True)

            with col2:
                venue_revenue = df.groupby('venue_name')['revenue'].sum().reset_index().sort_values('revenue', ascending=False)
                fig = px.bar(venue_revenue, x='venue_name', y='revenue',
                            title='Revenue by Venue')
                fig.update_xaxes(tickangle=-45)
                st.plotly_chart(fig, use_container_width=True)

        with tab2:
            venue_details = df.groupby(['venue_name', 'city']).agg({
                'tickets_sold': 'sum',
                'revenue': 'sum',
                'avg_price': 'mean'
            }).reset_index().sort_values('revenue', ascending=False)

            fig = px.bar(venue_details, x='venue_name', y='tickets_sold',
                        color='city', title='Tickets Sold by Venue and City')
            fig.update_xaxes(tickangle=-45)
            st.plotly_chart(fig, use_container_width=True)

            st.dataframe(venue_details, use_container_width=True)

        with tab3:
            df['period'] = df['year'].astype(str) + ' Q' + df['quarter'].astype(str)
            time_trend = df.groupby('period')['revenue'].sum().reset_index()

            fig = px.line(time_trend, x='period', y='revenue',
                         title='Revenue Trend Over Time',
                         markers=True)
            st.plotly_chart(fig, use_container_width=True)

        st.markdown("---")
        st.subheader("Detailed Data")
        st.dataframe(df, use_container_width=True)

# ==============================================================================
# OLAP OPERATION 5: PIVOT (Revenue by Team/Quarter)
# ==============================================================================
elif operation.startswith("5."):
    st.markdown("""
    <div class="olap-operation">
        <strong>Pivot Operation:</strong> Rotate data cube to view from different perspective
        <br>View: Teams as rows, Quarters as columns, Revenue as values
    </div>
    """, unsafe_allow_html=True)

    # Apply global filters
    filtered_df = apply_filters(sales_df)

    # Aggregate by team and quarter
    df = filtered_df.groupby(['home_team', 'venue_city', 'year', 'quarter']).agg({
        'sales_key': 'count',
        'revenue': 'sum',
        'sale_price': 'mean'
    }).reset_index()
    df.columns = ['team_name', 'city', 'year', 'quarter', 'tickets_sold', 'revenue', 'avg_price']

    # Select metric to pivot
    metric = st.selectbox(
        "Select Metric to Pivot",
        ["revenue", "tickets_sold", "avg_price"],
        format_func=lambda x: {
            'revenue': 'Revenue ($)',
            'tickets_sold': 'Tickets Sold',
            'avg_price': 'Average Price ($)'
        }[x]
    )

    # Select year
    selected_year = st.selectbox("Select Year", sorted(df['year'].unique()))

    # Filter and pivot
    year_df = df[df['year'] == selected_year]
    year_df['quarter_label'] = 'Q' + year_df['quarter'].astype(str)

    pivot_table = year_df.pivot_table(
        index=['team_name', 'city'],
        columns='quarter_label',
        values=metric,
        aggfunc='sum',
        fill_value=0
    ).reset_index()

    # Calculate totals
    quarter_cols = [col for col in pivot_table.columns if col.startswith('Q')]
    pivot_table['Total'] = pivot_table[quarter_cols].sum(axis=1)
    pivot_table = pivot_table.sort_values('Total', ascending=False)

    st.subheader(f"Pivot Table: {metric.replace('_', ' ').title()} by Team and Quarter ({selected_year})")

    # Display pivot table
    st.dataframe(
        pivot_table.style.format({
            col: '{:,.2f}' if metric in ['revenue', 'avg_price'] else '{:,.0f}'
            for col in quarter_cols + ['Total']
        }).background_gradient(subset=quarter_cols + ['Total'], cmap='YlOrRd'),
        use_container_width=True
    )

    st.markdown("---")

    # Visualizations
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Top 10 Teams by Total")
        top_teams = pivot_table.head(10)
        fig = px.bar(top_teams, x='team_name', y='Total',
                    hover_data=['city'],
                    title=f'Top 10 Teams by {metric.replace("_", " ").title()}')
        fig.update_xaxes(tickangle=-45)
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("Quarterly Distribution")
        quarterly_totals = year_df.groupby('quarter')[metric].sum().reset_index()
        quarterly_totals['quarter_label'] = 'Q' + quarterly_totals['quarter'].astype(str)
        fig = px.pie(quarterly_totals, values=metric, names='quarter_label',
                    title=f'Total {metric.replace("_", " ").title()} by Quarter')
        st.plotly_chart(fig, use_container_width=True)

    # Heatmap
    st.subheader("Heatmap View")
    heatmap_data = pivot_table.set_index('team_name')[quarter_cols]

    fig = go.Figure(data=go.Heatmap(
        z=heatmap_data.values,
        x=heatmap_data.columns,
        y=heatmap_data.index,
        colorscale='YlOrRd',
        text=heatmap_data.values,
        texttemplate='%{text:.0f}',
        textfont={"size": 10}
    ))
    fig.update_layout(
        title=f'{metric.replace("_", " ").title()} Heatmap by Team and Quarter',
        height=600
    )
    st.plotly_chart(fig, use_container_width=True)

# ==============================================================================
# OLAP OPERATION 6: DRILL-ACROSS (Sales vs Attendance)
# ==============================================================================
elif operation.startswith("6."):
    st.markdown("""
    <div class="olap-operation">
        <strong>Drill-across Operation:</strong> Combine data from multiple fact tables
        <br>Join Fact_Sales and Fact_Attendance through conformed dimensions
    </div>
    """, unsafe_allow_html=True)

    # Apply global filters
    filtered_sales = apply_filters(sales_df)
    filtered_attendance = apply_filters(attendance_df)

    # Merge sales and attendance on ticket_id
    merged_df = filtered_sales.merge(
        filtered_attendance[['ticket_id', 'scan_timestamp', 'gate_number']],
        on='ticket_id',
        how='left'
    )

    # Aggregate by event
    df = merged_df.groupby(['event_date', 'event_type', 'home_team', 'away_team',
                            'venue_name', 'capacity', 'rivalry_game_flag']).agg({
        'ticket_id': 'count',
        'scan_timestamp': lambda x: x.notna().sum(),
        'revenue': 'sum',
        'sale_price': 'mean'
    }).reset_index()

    df.columns = ['event_date', 'event_type', 'home_team', 'away_team', 'venue_name',
                  'capacity', 'rivalry_game_flag', 'tickets_sold', 'tickets_scanned',
                  'revenue', 'avg_price']

    df['no_shows'] = df['tickets_sold'] - df['tickets_scanned']
    df['attendance_rate'] = (df['tickets_scanned'] / df['tickets_sold'] * 100).round(2)
    df['no_show_rate'] = (df['no_shows'] / df['tickets_sold'] * 100).round(2)

    # Summary metrics
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Events", len(df))
    with col2:
        st.metric("Total Tickets Sold", f"{df['tickets_sold'].sum():,}")
    with col3:
        st.metric("Total Attendance", f"{df['tickets_scanned'].sum():,}")
    with col4:
        overall_noshow = (df['no_shows'].sum() / df['tickets_sold'].sum() * 100)
        st.metric("Overall No-Show Rate", f"{overall_noshow:.2f}%")

    st.markdown("---")

    # Visualizations
    tab1, tab2, tab3 = st.tabs(["No-Show Analysis", "Event Type Comparison", "Venue Analysis"])

    with tab1:
        st.subheader("Sales vs Attendance Analysis")

        col1, col2 = st.columns(2)

        with col1:
            # Scatter plot
            fig = px.scatter(df, x='tickets_sold', y='tickets_scanned',
                           size='revenue', hover_data=['venue_name', 'event_type'],
                           title='Tickets Sold vs Tickets Scanned',
                           labels={'tickets_sold': 'Tickets Sold',
                                  'tickets_scanned': 'Tickets Scanned'})
            # Add diagonal line (perfect attendance)
            max_val = max(df['tickets_sold'].max(), df['tickets_scanned'].max())
            fig.add_trace(go.Scatter(x=[0, max_val], y=[0, max_val],
                                    mode='lines', name='Perfect Attendance',
                                    line=dict(dash='dash', color='red')))
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            # No-show rate distribution
            fig = px.histogram(df, x='no_show_rate', nbins=20,
                             title='No-Show Rate Distribution',
                             labels={'no_show_rate': 'No-Show Rate (%)'})
            st.plotly_chart(fig, use_container_width=True)

        # Top no-show events
        st.subheader("Events with Highest No-Show Rates")
        high_noshow = df.nlargest(10, 'no_show_rate')[
            ['event_date', 'home_team', 'away_team', 'venue_name',
             'tickets_sold', 'tickets_scanned', 'no_show_rate', 'revenue']
        ]
        st.dataframe(high_noshow, use_container_width=True)

    with tab2:
        st.subheader("Comparison by Event Type")

        event_comparison = df.groupby('event_type').agg({
            'tickets_sold': 'sum',
            'tickets_scanned': 'sum',
            'no_shows': 'sum',
            'revenue': 'sum',
            'attendance_rate': 'mean',
            'no_show_rate': 'mean'
        }).reset_index()

        col1, col2 = st.columns(2)

        with col1:
            fig = px.bar(event_comparison, x='event_type',
                        y=['tickets_sold', 'tickets_scanned'],
                        title='Sales vs Attendance by Event Type',
                        barmode='group')
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            fig = px.bar(event_comparison, x='event_type', y='no_show_rate',
                        title='Average No-Show Rate by Event Type',
                        labels={'no_show_rate': 'No-Show Rate (%)'})
            st.plotly_chart(fig, use_container_width=True)

        st.dataframe(event_comparison, use_container_width=True)

    with tab3:
        st.subheader("Venue Performance")

        venue_analysis = df.groupby('venue_name').agg({
            'tickets_sold': 'sum',
            'tickets_scanned': 'sum',
            'no_show_rate': 'mean',
            'revenue': 'sum',
            'capacity': 'first'
        }).reset_index()
        venue_analysis['capacity_utilization'] = (
            venue_analysis['tickets_sold'] / venue_analysis['capacity'] * 100
        )
        venue_analysis = venue_analysis.sort_values('revenue', ascending=False)

        col1, col2 = st.columns(2)

        with col1:
            top_venues = venue_analysis.head(10)
            fig = px.bar(top_venues, x='venue_name', y='revenue',
                        title='Top 10 Venues by Revenue')
            fig.update_xaxes(tickangle=-45)
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            fig = px.scatter(venue_analysis, x='capacity_utilization', y='no_show_rate',
                           size='revenue', hover_data=['venue_name'],
                           title='Capacity Utilization vs No-Show Rate',
                           labels={'capacity_utilization': 'Capacity Utilization (%)',
                                  'no_show_rate': 'No-Show Rate (%)'})
            st.plotly_chart(fig, use_container_width=True)

        st.dataframe(venue_analysis, use_container_width=True)

# ==============================================================================
# OLAP OPERATION 7: DRILL-THROUGH (Event Details)
# ==============================================================================
elif operation.startswith("7."):
    st.markdown("""
    <div class="olap-operation">
        <strong>Drill-through Operation:</strong> Navigate from summary to detailed transaction data
        <br>Click through from aggregated metrics to individual ticket transactions
    </div>
    """, unsafe_allow_html=True)

    # Apply global filters
    filtered_df = apply_filters(sales_df)

    # Step 1: Show aggregated events
    events_df = filtered_df.groupby(['event_key', 'event_date', 'event_type',
                                     'home_team', 'away_team', 'venue_name',
                                     'rivalry_game_flag']).agg({
        'sales_key': 'count',
        'revenue': 'sum',
        'sale_price': 'mean'
    }).reset_index()
    events_df.columns = ['event_key', 'event_date', 'event_type', 'home_team', 'away_team',
                         'venue_name', 'rivalry_game_flag', 'total_tickets', 'total_revenue', 'avg_price']
    events_df = events_df.sort_values('event_date', ascending=False).reset_index(drop=True)

    st.subheader("Step 1: Select an Event (Aggregated View)")

    # Display events with selection
    event_selection = st.selectbox(
        "Select Event to Drill Through",
        options=events_df.index,
        format_func=lambda x: f"{str(events_df.loc[x, 'event_date'])} - {events_df.loc[x, 'home_team']} vs {events_df.loc[x, 'away_team']} ({events_df.loc[x, 'venue_name']})"
    )

    selected_event = events_df.loc[event_selection]

    # Display selected event summary
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Date", str(selected_event['event_date']))
    with col2:
        st.metric("Tickets Sold", f"{selected_event['total_tickets']:,.0f}")
    with col3:
        st.metric("Revenue", f"${selected_event['total_revenue']:,.2f}")
    with col4:
        st.metric("Avg Price", f"${selected_event['avg_price']:.2f}")

    st.info(f"**Matchup:** {selected_event['home_team']} vs {selected_event['away_team']} at {selected_event['venue_name']}")

    st.markdown("---")
    st.subheader("Step 2: Drill Through to Transaction Details")

    # Step 2: Get detailed transactions for selected event
    details_df = filtered_df[filtered_df['event_key'] == selected_event['event_key']].copy()

    # Merge with attendance
    details_df = details_df.merge(
        attendance_df[['ticket_id', 'scan_timestamp', 'gate_number']],
        on='ticket_id',
        how='left'
    )
    details_df['attended'] = details_df['scan_timestamp'].notna().map({True: 'Yes', False: 'No'})

    # Detailed analysis tabs
    tab1, tab2, tab3 = st.tabs(["Pricing Analysis", "Seating Distribution", "Customer Analysis"])

    with tab1:
        col1, col2 = st.columns(2)

        with col1:
            st.subheader("Price Distribution")
            fig = px.histogram(details_df, x='sale_price', nbins=30,
                             title='Ticket Price Distribution')
            st.plotly_chart(fig, use_container_width=True)

            st.metric("Min Price", f"${details_df['sale_price'].min():.2f}")
            st.metric("Max Price", f"${details_df['sale_price'].max():.2f}")
            st.metric("Median Price", f"${details_df['sale_price'].median():.2f}")

        with col2:
            st.subheader("Sales Channel")
            channel_sales = details_df.groupby('purchase_channel').size().reset_index(name='count')
            fig = px.pie(channel_sales, values='count', names='purchase_channel',
                        title='Sales by Channel')
            st.plotly_chart(fig, use_container_width=True)

            promo_count = details_df['promo_name'].notna().sum()
            st.metric("Tickets with Promotion", f"{promo_count} ({promo_count/len(details_df)*100:.1f}%)")

    with tab2:
        st.subheader("Seating Analysis")

        section_analysis = details_df.groupby('seat_section').agg({
            'ticket_id': 'count',
            'sale_price': 'mean'
        }).reset_index()
        section_analysis.columns = ['seat_section', 'tickets_sold', 'avg_price']
        section_analysis = section_analysis.sort_values('tickets_sold', ascending=False)

        col1, col2 = st.columns(2)

        with col1:
            fig = px.bar(section_analysis, x='seat_section', y='tickets_sold',
                        title='Tickets Sold by Section')
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            fig = px.bar(section_analysis, x='seat_section', y='avg_price',
                        title='Average Price by Section')
            st.plotly_chart(fig, use_container_width=True)

    with tab3:
        st.subheader("Customer Demographics")

        col1, col2 = st.columns(2)

        with col1:
            customer_type = details_df.groupby('customer_type').size().reset_index(name='count')
            fig = px.pie(customer_type, values='count', names='customer_type',
                        title='Customer Type Distribution')
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            loyalty_dist = details_df.groupby('loyalty_tier').size().reset_index(name='count')
            fig = px.bar(loyalty_dist, x='loyalty_tier', y='count',
                        title='Loyalty Tier Distribution')
            st.plotly_chart(fig, use_container_width=True)

        # Attendance analysis
        attendance_rate = (details_df['attended'] == 'Yes').sum() / len(details_df) * 100
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Attended", (details_df['attended'] == 'Yes').sum())
        with col2:
            st.metric("No-Show", (details_df['attended'] == 'No').sum())
        with col3:
            st.metric("Attendance Rate", f"{attendance_rate:.1f}%")

    # Full transaction details
    st.markdown("---")
    st.subheader("Complete Transaction Details")

    # Add search/filter
    search_term = st.text_input("Search by Customer Name, Seat Section, or Ticket ID")
    if search_term:
        mask = (
            details_df['customer_name'].str.contains(search_term, case=False, na=False) |
            details_df['seat_section'].str.contains(search_term, case=False, na=False) |
            details_df['ticket_id'].astype(str).str.contains(search_term, na=False)
        )
        filtered_details = details_df[mask]
        st.caption(f"Showing {len(filtered_details)} of {len(details_df)} transactions")
        st.dataframe(filtered_details, use_container_width=True)
    else:
        st.dataframe(details_df, use_container_width=True)

    # Download option
    csv = details_df.to_csv(index=False)
    st.download_button(
        label="Download Transaction Details (CSV)",
        data=csv,
        file_name=f"event_{selected_event['event_key']}_transactions.csv",
        mime="text/csv"
    )

# ==============================================================================
# OLAP OPERATION 8: RANKING (Top Performers)
# ==============================================================================
elif operation.startswith("8."):
    st.markdown("""
    <div class="olap-operation">
        <strong>Ranking Operation:</strong> Identify and rank top/bottom performers
        <br>Apply ranking functions: TOP N, BOTTOM N, TOP %
    </div>
    """, unsafe_allow_html=True)

    # Ranking category selection
    ranking_category = st.selectbox(
        "Select Ranking Category",
        ["Teams", "Venues", "Customers", "Events", "Promotions"]
    )

    # Ranking direction
    col1, col2 = st.columns([1, 3])
    with col1:
        direction = st.radio("Direction", ["Top", "Bottom"])
    with col2:
        n_items = st.slider("Number of Items", 5, 20, 10)

    st.markdown("---")

    # Apply global filters
    filtered_df = apply_filters(sales_df)

    # ====================
    # TEAMS RANKING
    # ====================
    if ranking_category == "Teams":
        df = filtered_df.groupby(['home_team', 'venue_city']).agg({
            'event_key': 'nunique',
            'sales_key': 'count',
            'revenue': 'sum',
            'sale_price': 'mean',
            'customer_key': 'nunique'
        }).reset_index()
        df.columns = ['team_name', 'city', 'events_hosted', 'total_tickets_sold',
                      'total_revenue', 'avg_ticket_price', 'unique_customers']

        # Add rankings
        df['revenue_rank'] = df['total_revenue'].rank(ascending=False, method='dense')
        df['tickets_rank'] = df['total_tickets_sold'].rank(ascending=False, method='dense')
        df['price_rank'] = df['avg_ticket_price'].rank(ascending=False, method='dense')

        df = df.sort_values('total_revenue', ascending=False)

        # Filter based on direction
        if direction == "Top":
            display_df = df.head(n_items)
            title_prefix = f"Top {n_items}"
        else:
            display_df = df.tail(n_items).sort_values('total_revenue')
            title_prefix = f"Bottom {n_items}"

        st.subheader(f"{title_prefix} Teams by Revenue")

        # Visualizations
        col1, col2 = st.columns(2)

        with col1:
            fig = px.bar(display_df, x='team_name', y='total_revenue',
                        title=f'{title_prefix} Teams - Revenue',
                        labels={'total_revenue': 'Revenue ($)', 'team_name': 'Team'})
            fig.update_xaxes(tickangle=-45)
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            fig = px.scatter(display_df, x='total_tickets_sold', y='avg_ticket_price',
                           size='total_revenue', hover_data=['team_name', 'city'],
                           title='Tickets Sold vs Average Price',
                           labels={'total_tickets_sold': 'Tickets Sold',
                                  'avg_ticket_price': 'Avg Price ($)'})
            st.plotly_chart(fig, use_container_width=True)

        # Data table
        st.dataframe(display_df, use_container_width=True)

    # ====================
    # VENUES RANKING
    # ====================
    elif ranking_category == "Venues":
        df = filtered_df.groupby(['venue_name', 'venue_city', 'venue_state',
                                  'capacity', 'capacity_category']).agg({
            'event_key': 'nunique',
            'sales_key': 'count',
            'revenue': 'sum',
            'sale_price': 'mean'
        }).reset_index()
        df.columns = ['venue_name', 'city', 'state', 'capacity', 'capacity_category',
                      'events_hosted', 'total_tickets_sold', 'total_revenue', 'avg_ticket_price']

        df['avg_capacity_utilization'] = (
            df['total_tickets_sold'] / (df['capacity'] * df['events_hosted']) * 100
        ).round(2)
        df['revenue_rank'] = df['total_revenue'].rank(ascending=False, method='dense')
        df = df.sort_values('total_revenue', ascending=False)

        if direction == "Top":
            display_df = df.head(n_items)
            title_prefix = f"Top {n_items}"
        else:
            display_df = df.tail(n_items).sort_values('total_revenue')
            title_prefix = f"Bottom {n_items}"

        st.subheader(f"{title_prefix} Venues by Revenue")

        col1, col2 = st.columns(2)

        with col1:
            fig = px.bar(display_df, x='venue_name', y='total_revenue',
                        color='capacity_category',
                        title=f'{title_prefix} Venues - Revenue')
            fig.update_xaxes(tickangle=-45)
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            fig = px.scatter(display_df, x='capacity', y='avg_capacity_utilization',
                           size='total_revenue', hover_data=['venue_name'],
                           title='Capacity vs Utilization Rate',
                           labels={'capacity': 'Venue Capacity',
                                  'avg_capacity_utilization': 'Avg Utilization (%)'})
            st.plotly_chart(fig, use_container_width=True)

        st.dataframe(display_df, use_container_width=True)

    # ====================
    # CUSTOMERS RANKING
    # ====================
    elif ranking_category == "Customers":
        df = filtered_df.groupby(['customer_id', 'customer_name', 'customer_type',
                                  'loyalty_tier', 'customer_city', 'customer_state']).agg({
            'sales_key': 'count',
            'revenue': 'sum',
            'sale_price': 'mean',
            'event_key': 'nunique',
            'sale_date': ['min', 'max']
        }).reset_index()
        df.columns = ['customer_id', 'customer_name', 'customer_type', 'loyalty_tier',
                      'city', 'state', 'total_purchases', 'total_spent', 'avg_ticket_price',
                      'events_attended_count', 'first_purchase_date', 'last_purchase_date']

        df['spending_rank'] = df['total_spent'].rank(ascending=False, method='dense')
        df = df.sort_values('total_spent', ascending=False)

        if direction == "Top":
            display_df = df.head(n_items)
            title_prefix = f"Top {n_items}"
        else:
            display_df = df.tail(n_items).sort_values('total_spent')
            title_prefix = f"Bottom {n_items}"

        st.subheader(f"{title_prefix} Customers by Total Spending")

        col1, col2 = st.columns(2)

        with col1:
            fig = px.bar(display_df, x='customer_name', y='total_spent',
                        color='loyalty_tier',
                        title=f'{title_prefix} Customers - Spending')
            fig.update_xaxes(tickangle=-45)
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            fig = px.scatter(display_df, x='total_purchases', y='avg_ticket_price',
                           size='total_spent', hover_data=['customer_name', 'loyalty_tier'],
                           title='Purchase Frequency vs Avg Ticket Price',
                           labels={'total_purchases': 'Total Purchases',
                                  'avg_ticket_price': 'Avg Price ($)'})
            st.plotly_chart(fig, use_container_width=True)

        # Customer type analysis
        type_analysis = display_df.groupby('customer_type').agg({
            'total_spent': 'sum',
            'total_purchases': 'sum'
        }).reset_index()

        col1, col2 = st.columns(2)
        with col1:
            fig = px.pie(type_analysis, values='total_spent', names='customer_type',
                        title='Spending by Customer Type')
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            loyalty_analysis = display_df.groupby('loyalty_tier').agg({
                'total_spent': 'sum'
            }).reset_index()
            fig = px.bar(loyalty_analysis, x='loyalty_tier', y='total_spent',
                        title='Spending by Loyalty Tier')
            st.plotly_chart(fig, use_container_width=True)

        st.dataframe(display_df, use_container_width=True)

    # ====================
    # EVENTS RANKING
    # ====================
    elif ranking_category == "Events":
        df = filtered_df.groupby(['event_date', 'event_type', 'home_team', 'away_team',
                                  'venue_name', 'rivalry_game_flag']).agg({
            'sales_key': 'count',
            'revenue': 'sum',
            'sale_price': 'mean',
            'customer_key': 'nunique'
        }).reset_index()
        df.columns = ['event_date', 'event_type', 'home_team', 'away_team', 'venue_name',
                      'rivalry_game_flag', 'tickets_sold', 'revenue', 'avg_price', 'unique_customers']

        df['revenue_rank'] = df['revenue'].rank(ascending=False, method='dense')
        df['matchup'] = df['home_team'] + ' vs ' + df['away_team']
        df = df.sort_values('revenue', ascending=False)

        if direction == "Top":
            display_df = df.head(n_items)
            title_prefix = f"Top {n_items}"
        else:
            display_df = df.tail(n_items).sort_values('revenue')
            title_prefix = f"Bottom {n_items}"

        st.subheader(f"{title_prefix} Events by Revenue")

        col1, col2 = st.columns(2)

        with col1:
            fig = px.bar(display_df, x='matchup', y='revenue',
                        color='event_type',
                        title=f'{title_prefix} Events - Revenue')
            fig.update_xaxes(tickangle=-45)
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            fig = px.scatter(display_df, x='tickets_sold', y='avg_price',
                           size='revenue', hover_data=['matchup', 'venue_name'],
                           title='Tickets Sold vs Average Price',
                           labels={'tickets_sold': 'Tickets Sold',
                                  'avg_price': 'Avg Price ($)'})
            st.plotly_chart(fig, use_container_width=True)

        # Event type analysis
        event_type_analysis = display_df.groupby('event_type').agg({
            'revenue': 'sum',
            'tickets_sold': 'sum'
        }).reset_index()

        col1, col2 = st.columns(2)
        with col1:
            fig = px.pie(event_type_analysis, values='revenue', names='event_type',
                        title='Revenue by Event Type')
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            rivalry_count = display_df[display_df['rivalry_game_flag'] == True].shape[0]
            regular_count = display_df[display_df['rivalry_game_flag'] == False].shape[0]
            rivalry_data = pd.DataFrame({
                'Type': ['Rivalry', 'Regular'],
                'Count': [rivalry_count, regular_count]
            })
            fig = px.bar(rivalry_data, x='Type', y='Count',
                        title='Rivalry vs Regular Games')
            st.plotly_chart(fig, use_container_width=True)

        st.dataframe(display_df, use_container_width=True)

    # ====================
    # PROMOTIONS RANKING
    # ====================
    elif ranking_category == "Promotions":
        # Filter out rows without promotions
        promo_df = filtered_df[filtered_df['promo_name'].notna()].copy()

        if len(promo_df) == 0:
            st.warning("No promotion data available in the filtered dataset.")
        else:
            df = promo_df.groupby(['promo_name', 'promotion_type', 'discount_rate']).agg({
                'sales_key': 'count',
                'revenue': 'sum',
                'discount_amount': 'sum',
                'sale_price': 'mean',
                'customer_key': 'nunique',
                'event_key': 'nunique'
            }).reset_index()
            df.columns = ['promo_name', 'promotion_type', 'discount_rate', 'tickets_sold',
                          'revenue_generated', 'total_discount', 'avg_sale_price',
                          'unique_customers', 'events_used']

            df['effectiveness_score'] = (df['revenue_generated'] / df['total_discount']).round(2)
            df['revenue_rank'] = df['revenue_generated'].rank(ascending=False, method='dense')
            df = df.sort_values('revenue_generated', ascending=False)

            if direction == "Top":
                display_df = df.head(n_items)
                title_prefix = f"Top {n_items}"
            else:
                display_df = df.tail(n_items).sort_values('revenue_generated')
                title_prefix = f"Bottom {n_items}"

            st.subheader(f"{title_prefix} Promotions by Revenue Generated")

            col1, col2 = st.columns(2)

            with col1:
                fig = px.bar(display_df, x='promo_name', y='revenue_generated',
                            color='promotion_type',
                            title=f'{title_prefix} Promotions - Revenue')
                fig.update_xaxes(tickangle=-45)
                st.plotly_chart(fig, use_container_width=True)

            with col2:
                fig = px.scatter(display_df, x='tickets_sold', y='effectiveness_score',
                               size='revenue_generated', hover_data=['promo_name'],
                               title='Tickets Sold vs Effectiveness (Revenue/Discount)',
                               labels={'tickets_sold': 'Tickets Sold',
                                      'effectiveness_score': 'Effectiveness Score'})
                st.plotly_chart(fig, use_container_width=True)

            # Promotion type analysis
            type_analysis = display_df.groupby('promotion_type').agg({
                'revenue_generated': 'sum',
                'total_discount': 'sum',
                'tickets_sold': 'sum'
            }).reset_index()

            col1, col2 = st.columns(2)
            with col1:
                fig = px.pie(type_analysis, values='revenue_generated', names='promotion_type',
                            title='Revenue by Promotion Type')
                st.plotly_chart(fig, use_container_width=True)

            with col2:
                fig = px.bar(type_analysis, x='promotion_type', y='total_discount',
                            title='Total Discount by Promotion Type')
                st.plotly_chart(fig, use_container_width=True)

            st.dataframe(display_df, use_container_width=True)

# Footer
st.markdown("---")
st.markdown("""
<div style='text-align: center; color: #666;'>
    <p>Enhanced Interactive Dashboard | Sports Ticketing Analytics | Group 16</p>
    <p>Features: In-Memory Filtering • Custom Styling • Global Filters • 8 OLAP Operations</p>
</div>
""", unsafe_allow_html=True)
