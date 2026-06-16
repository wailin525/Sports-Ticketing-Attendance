"""
Sports Ticketing Analytics Dashboard
Interactive dashboard implementing 8 OLAP operations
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
    page_title="Sports Ticketing Analytics",
    page_icon=":bar_chart:",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Database connection using SQLAlchemy
@st.cache_resource
def get_engine():
    """Create SQLAlchemy engine"""
    # Update password here
    return create_engine('postgresql://postgres:pass123@localhost/sports_tickets_dw')

@st.cache_data(ttl=600)
def run_query(query):
    """Execute query and return dataframe"""
    engine = get_engine()
    df = pd.read_sql_query(query, engine)
    return df

# Sidebar
st.sidebar.title("Sports Ticketing Analytics")
st.sidebar.markdown("---")

# OLAP Operation Selection
operation = st.sidebar.selectbox(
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

st.sidebar.markdown("---")
st.sidebar.info("""
**Data Warehouse Stats:**
- 2,533 Ticket Sales
- 1,123 Attendances
- 55.67% No-Show Rate
- $431,393 Total Revenue
""")

# Main content
st.title("Sports Ticketing Data Warehouse")
st.markdown(f"### {operation}")
st.markdown("---")

# ==============================================================================
# OLAP OPERATION 1: ROLL-UP (Time Hierarchy)
# ==============================================================================
if operation.startswith("1."):
    st.markdown("""
    **Roll-up Operation:** Aggregate sales from daily → monthly → quarterly → yearly

    Demonstrates moving up the time dimension hierarchy.
    """)

    # Query
    query = """
    SELECT
        d.year,
        d.quarter,
        d.month_name,
        COUNT(fs.sales_key) as total_sales,
        SUM(fs.revenue)::DECIMAL(12,2) as total_revenue,
        AVG(fs.sale_price)::DECIMAL(10,2) as avg_ticket_price,
        COUNT(DISTINCT fs.customer_key) as unique_customers
    FROM dw.fact_sales fs
    JOIN dw.dim_date d ON fs.sale_date_key = d.date_key
    GROUP BY d.year, d.quarter, d.month_name, d.month_number
    ORDER BY d.year, d.quarter, d.month_number
    """

    df = run_query(query)

    # Tabs for different views
    tab1, tab2, tab3 = st.tabs(["Yearly", "Quarterly", "Monthly"])

    with tab1:
        st.subheader("Revenue by Year (Roll-up to Year)")
        yearly = df.groupby('year').agg({
            'total_sales': 'sum',
            'total_revenue': 'sum',
            'avg_ticket_price': 'mean',
            'unique_customers': 'sum'
        }).reset_index()

        col1, col2 = st.columns(2)
        with col1:
            fig = px.bar(yearly, x='year', y='total_revenue',
                        title='Total Revenue by Year',
                        labels={'total_revenue': 'Revenue ($)', 'year': 'Year'})
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            fig = px.line(yearly, x='year', y='total_sales',
                         title='Total Sales by Year',
                         labels={'total_sales': 'Sales Count', 'year': 'Year'})
            st.plotly_chart(fig, use_container_width=True)

        st.dataframe(yearly, use_container_width=True)

    with tab2:
        st.subheader("Revenue by Quarter (Roll-up to Quarter)")
        quarterly = df.groupby(['year', 'quarter']).agg({
            'total_sales': 'sum',
            'total_revenue': 'sum',
            'avg_ticket_price': 'mean'
        }).reset_index()
        quarterly['year_quarter'] = quarterly['year'].astype(str) + ' Q' + quarterly['quarter'].astype(str)

        fig = px.bar(quarterly, x='year_quarter', y='total_revenue',
                    title='Revenue by Quarter',
                    labels={'total_revenue': 'Revenue ($)', 'year_quarter': 'Quarter'})
        st.plotly_chart(fig, use_container_width=True)

        st.dataframe(quarterly, use_container_width=True)

    with tab3:
        st.subheader("Revenue by Month (Detailed View)")
        df['year_month'] = df['year'].astype(str) + ' ' + df['month_name']

        fig = px.line(df, x='year_month', y='total_revenue',
                     title='Revenue Trend by Month',
                     labels={'total_revenue': 'Revenue ($)', 'year_month': 'Month'})
        fig.update_xaxes(tickangle=-45)
        st.plotly_chart(fig, use_container_width=True)

        st.dataframe(df[['year', 'quarter', 'month_name', 'total_sales',
                        'total_revenue', 'avg_ticket_price']], use_container_width=True)

# ==============================================================================
# OLAP OPERATION 2: DRILL-DOWN (Venue Analysis)
# ==============================================================================
elif operation.startswith("2."):
    st.markdown("""
    **Drill-down Operation:** Start with league totals, drill into venue details

    Navigate from high-level league revenue down to individual venue performance.
    """)

    # League-level query
    league_query = """
    SELECT
        t.league,
        COUNT(fs.sales_key) as total_sales,
        SUM(fs.revenue)::DECIMAL(12,2) as total_revenue,
        AVG(fs.sale_price)::DECIMAL(10,2) as avg_price,
        COUNT(DISTINCT v.venue_key) as venues,
        COUNT(DISTINCT e.event_key) as events
    FROM dw.fact_sales fs
    JOIN dw.dim_event e ON fs.event_key = e.event_key
    JOIN dw.dim_team t ON e.home_team_key = t.team_key
    JOIN dw.dim_venue v ON e.venue_key = v.venue_key
    GROUP BY t.league
    ORDER BY total_revenue DESC
    """

    league_df = run_query(league_query)

    st.subheader("Step 1: League Level (Aggregated)")
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Total Sales", f"{league_df['total_sales'].sum():,}")
    with col2:
        st.metric("Total Revenue", f"${league_df['total_revenue'].sum():,.2f}")
    with col3:
        st.metric("Avg Price", f"${league_df['avg_price'].mean():.2f}")

    st.dataframe(league_df, use_container_width=True)

    st.markdown("---")
    st.subheader("Step 2: Drill Down to Venue Level")

    # Venue-level query
    venue_query = """
    SELECT
        t.league,
        v.venue_name,
        v.city,
        v.state,
        v.capacity,
        v.capacity_category,
        COUNT(fs.sales_key) as total_sales,
        SUM(fs.revenue)::DECIMAL(12,2) as total_revenue,
        AVG(fs.sale_price)::DECIMAL(10,2) as avg_price,
        COUNT(DISTINCT e.event_key) as events_hosted,
        ROUND(100.0 * COUNT(fs.sales_key) / v.capacity, 2) as capacity_utilization_pct
    FROM dw.fact_sales fs
    JOIN dw.dim_event e ON fs.event_key = e.event_key
    JOIN dw.dim_team t ON e.home_team_key = t.team_key
    JOIN dw.dim_venue v ON e.venue_key = v.venue_key
    GROUP BY t.league, v.venue_name, v.city, v.state, v.capacity, v.capacity_category
    ORDER BY total_revenue DESC
    """

    venue_df = run_query(venue_query)

    # Filter by league
    selected_league = st.selectbox("Select League to Drill Down", league_df['league'].unique())
    filtered_venues = venue_df[venue_df['league'] == selected_league]

    col1, col2 = st.columns(2)
    with col1:
        fig = px.bar(filtered_venues.head(10),
                    x='venue_name', y='total_revenue',
                    title=f'Top 10 Venues by Revenue - {selected_league}',
                    labels={'total_revenue': 'Revenue ($)', 'venue_name': 'Venue'})
        fig.update_xaxes(tickangle=-45)
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        fig = px.scatter(filtered_venues,
                        x='capacity', y='total_revenue',
                        size='total_sales',
                        hover_data=['venue_name', 'city'],
                        title=f'Capacity vs Revenue - {selected_league}',
                        labels={'capacity': 'Venue Capacity', 'total_revenue': 'Revenue ($)'})
        st.plotly_chart(fig, use_container_width=True)

    st.dataframe(filtered_venues, use_container_width=True)

# ==============================================================================
# OLAP OPERATION 3: SLICE (Single Dimension Filter)
# ==============================================================================
elif operation.startswith("3."):
    st.markdown("""
    **Slice Operation:** Filter cube to show only Regular Season games

    Creates a subset by fixing event_type = 'Regular'
    """)

    query = """
    SELECT
        e.event_date,
        t_home.team_name as home_team,
        t_away.team_name as away_team,
        v.venue_name,
        e.rivalry_game_flag,
        COUNT(fs.sales_key) as tickets_sold,
        SUM(fs.revenue)::DECIMAL(12,2) as revenue,
        AVG(fs.sale_price)::DECIMAL(10,2) as avg_price,
        e.status
    FROM dw.fact_sales fs
    JOIN dw.dim_event e ON fs.event_key = e.event_key
    JOIN dw.dim_team t_home ON e.home_team_key = t_home.team_key
    JOIN dw.dim_team t_away ON e.away_team_key = t_away.team_key
    JOIN dw.dim_venue v ON e.venue_key = v.venue_key
    WHERE e.event_type = 'Regular'  -- SLICE on Regular Season only
    GROUP BY e.event_date, t_home.team_name, t_away.team_name,
             v.venue_name, e.rivalry_game_flag, e.status
    ORDER BY e.event_date DESC
    """

    df = run_query(query)

    # Summary metrics
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Regular Season Games", len(df))
    with col2:
        st.metric("Total Tickets Sold", f"{df['tickets_sold'].sum():,}")
    with col3:
        st.metric("Total Revenue", f"${df['revenue'].sum():,.2f}")
    with col4:
        rivalry_games = df[df['rivalry_game_flag'] == True]
        st.metric("Rivalry Games", len(rivalry_games))

    st.markdown("---")

    # Visualizations
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Revenue Distribution")
        fig = px.histogram(df, x='revenue', nbins=30,
                          title='Regular Season Revenue Distribution',
                          labels={'revenue': 'Revenue per Game ($)'})
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("Rivalry vs Non-Rivalry")
        rivalry_comparison = df.groupby('rivalry_game_flag').agg({
            'tickets_sold': 'sum',
            'revenue': 'sum',
            'avg_price': 'mean'
        }).reset_index()
        rivalry_comparison['rivalry_game_flag'] = rivalry_comparison['rivalry_game_flag'].map({
            True: 'Rivalry', False: 'Non-Rivalry'
        })

        fig = px.bar(rivalry_comparison, x='rivalry_game_flag', y='revenue',
                    title='Revenue: Rivalry vs Non-Rivalry Games',
                    labels={'revenue': 'Total Revenue ($)', 'rivalry_game_flag': 'Game Type'})
        st.plotly_chart(fig, use_container_width=True)

    # Data table with filters
    st.subheader("Regular Season Games Detail")

    # Add filters
    col1, col2 = st.columns(2)
    with col1:
        show_rivalry_only = st.checkbox("Show Rivalry Games Only")
    with col2:
        min_revenue = st.slider("Minimum Revenue",
                               int(df['revenue'].min()),
                               int(df['revenue'].max()),
                               int(df['revenue'].min()))

    filtered_df = df.copy()
    if show_rivalry_only:
        filtered_df = filtered_df[filtered_df['rivalry_game_flag'] == True]
    filtered_df = filtered_df[filtered_df['revenue'] >= min_revenue]

    st.dataframe(filtered_df, use_container_width=True)
    st.caption(f"Showing {len(filtered_df)} of {len(df)} games")

# ==============================================================================
# OLAP OPERATION 4: DICE (Multi-dimensional Filter)
# ==============================================================================
elif operation.startswith("4."):
    st.markdown("""
    **Dice Operation:** Filter on multiple dimensions simultaneously

    Select subcube by filtering: Time Period + Event Type + Venue + Price Range
    """)

    # Get filter options
    dates_query = "SELECT DISTINCT year, quarter FROM dw.dim_date ORDER BY year, quarter"
    event_types_query = "SELECT DISTINCT event_type FROM dw.dim_event ORDER BY event_type"
    venues_query = "SELECT DISTINCT venue_name FROM dw.dim_venue ORDER BY venue_name"

    dates_df = run_query(dates_query)
    event_types_df = run_query(event_types_query)
    venues_df = run_query(venues_query)

    # Filter controls
    st.subheader("Dice Filters (Multi-dimensional)")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        selected_years = st.multiselect(
            "Year",
            options=dates_df['year'].unique().tolist(),
            default=dates_df['year'].unique().tolist()
        )

    with col2:
        selected_quarters = st.multiselect(
            "Quarter",
            options=[1, 2, 3, 4],
            default=[1, 2, 3, 4]
        )

    with col3:
        selected_event_types = st.multiselect(
            "Event Type",
            options=event_types_df['event_type'].tolist(),
            default=event_types_df['event_type'].tolist()
        )

    with col4:
        selected_venues = st.multiselect(
            "Venue (select few)",
            options=venues_df['venue_name'].tolist(),
            default=venues_df['venue_name'].head(5).tolist()
        )

    price_range = st.slider(
        "Ticket Price Range ($)",
        min_value=0,
        max_value=500,
        value=(0, 500)
    )

    # Build dynamic query with filters
    query = f"""
    SELECT
        d.year,
        d.quarter,
        d.month_name,
        e.event_type,
        v.venue_name,
        v.city,
        t_home.team_name as home_team,
        COUNT(fs.sales_key) as tickets_sold,
        SUM(fs.revenue)::DECIMAL(12,2) as revenue,
        AVG(fs.sale_price)::DECIMAL(10,2) as avg_price,
        MIN(fs.sale_price)::DECIMAL(10,2) as min_price,
        MAX(fs.sale_price)::DECIMAL(10,2) as max_price
    FROM dw.fact_sales fs
    JOIN dw.dim_date d ON fs.sale_date_key = d.date_key
    JOIN dw.dim_event e ON fs.event_key = e.event_key
    JOIN dw.dim_venue v ON e.venue_key = v.venue_key
    JOIN dw.dim_team t_home ON e.home_team_key = t_home.team_key
    WHERE d.year IN ({','.join(map(str, selected_years))})
      AND d.quarter IN ({','.join(map(str, selected_quarters))})
      AND e.event_type IN ({','.join([f"'{x}'" for x in selected_event_types])})
      AND v.venue_name IN ({','.join([f"'{x}'" for x in selected_venues])})
      AND fs.sale_price BETWEEN {price_range[0]} AND {price_range[1]}
    GROUP BY d.year, d.quarter, d.month_name, e.event_type,
             v.venue_name, v.city, t_home.team_name, d.month_number
    ORDER BY d.year, d.quarter, d.month_number
    """

    df = run_query(query)

    if len(df) == 0:
        st.warning("No data matches the selected filters. Try broadening your criteria.")
    else:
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
    **Pivot Operation:** Rotate data cube to view from different perspective

    View: Teams as rows, Quarters as columns, Revenue as values
    """)

    query = """
    SELECT
        t.team_name,
        t.city,
        d.year,
        d.quarter,
        COUNT(fs.sales_key) as tickets_sold,
        SUM(fs.revenue)::DECIMAL(12,2) as revenue,
        AVG(fs.sale_price)::DECIMAL(10,2) as avg_price
    FROM dw.fact_sales fs
    JOIN dw.dim_event e ON fs.event_key = e.event_key
    JOIN dw.dim_team t ON e.home_team_key = t.team_key
    JOIN dw.dim_date d ON fs.sale_date_key = d.date_key
    GROUP BY t.team_name, t.city, d.year, d.quarter
    ORDER BY t.team_name, d.year, d.quarter
    """

    df = run_query(query)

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
    **Drill-across Operation:** Combine data from multiple fact tables

    Join Fact_Sales and Fact_Attendance through conformed dimensions
    """)

    query = """
    SELECT
        e.event_date,
        e.event_type,
        t_home.team_name as home_team,
        t_away.team_name as away_team,
        v.venue_name,
        v.capacity,
        e.rivalry_game_flag,
        COUNT(DISTINCT fs.ticket_id) as tickets_sold,
        COUNT(DISTINCT fa.ticket_id) as tickets_scanned,
        COUNT(DISTINCT fs.ticket_id) - COUNT(DISTINCT fa.ticket_id) as no_shows,
        ROUND(100.0 * COUNT(DISTINCT fa.ticket_id) /
              NULLIF(COUNT(DISTINCT fs.ticket_id), 0), 2) as attendance_rate,
        ROUND(100.0 * (COUNT(DISTINCT fs.ticket_id) - COUNT(DISTINCT fa.ticket_id)) /
              NULLIF(COUNT(DISTINCT fs.ticket_id), 0), 2) as no_show_rate,
        SUM(fs.revenue)::DECIMAL(12,2) as revenue,
        AVG(fs.sale_price)::DECIMAL(10,2) as avg_price
    FROM dw.fact_sales fs
    LEFT JOIN dw.fact_attendance fa ON fs.ticket_id = fa.ticket_id
    JOIN dw.dim_event e ON fs.event_key = e.event_key
    JOIN dw.dim_team t_home ON e.home_team_key = t_home.team_key
    JOIN dw.dim_team t_away ON e.away_team_key = t_away.team_key
    JOIN dw.dim_venue v ON e.venue_key = v.venue_key
    GROUP BY e.event_date, e.event_type, t_home.team_name, t_away.team_name,
             v.venue_name, v.capacity, e.rivalry_game_flag
    ORDER BY e.event_date DESC
    """

    df = run_query(query)

    # Summary metrics
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Events", len(df))
    with col2:
        st.metric("Total Tickets Sold", f"{df['tickets_sold'].sum():,}")
    with col3:
        st.metric("Total Attendance", f"{df['tickets_scanned'].sum():,}")
    with col4:
        overall_noshow = 100 - (df['tickets_scanned'].sum() / df['tickets_sold'].sum() * 100)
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
    **Drill-through Operation:** Navigate from summary to detailed transaction data

    Click through from aggregated metrics to individual ticket transactions
    """)

    # Step 1: Show aggregated events
    events_query = """
    SELECT
        e.event_key,
        e.event_date,
        e.event_type,
        t_home.team_name as home_team,
        t_away.team_name as away_team,
        v.venue_name,
        e.rivalry_game_flag,
        COUNT(fs.sales_key) as total_tickets,
        SUM(fs.revenue)::DECIMAL(12,2) as total_revenue,
        AVG(fs.sale_price)::DECIMAL(10,2) as avg_price
    FROM dw.fact_sales fs
    JOIN dw.dim_event e ON fs.event_key = e.event_key
    JOIN dw.dim_team t_home ON e.home_team_key = t_home.team_key
    JOIN dw.dim_team t_away ON e.away_team_key = t_away.team_key
    JOIN dw.dim_venue v ON e.venue_key = v.venue_key
    GROUP BY e.event_key, e.event_date, e.event_type, t_home.team_name,
             t_away.team_name, v.venue_name, e.rivalry_game_flag
    ORDER BY e.event_date DESC
    """

    events_df = run_query(events_query)

    st.subheader("Step 1: Select an Event (Aggregated View)")

    # Display events with selection
    event_selection = st.selectbox(
        "Select Event to Drill Through",
        options=events_df.index,
        format_func=lambda x: f"{events_df.loc[x, 'event_date']} - {events_df.loc[x, 'home_team']} vs {events_df.loc[x, 'away_team']} ({events_df.loc[x, 'venue_name']})"
    )

    selected_event = events_df.loc[event_selection]

    # Display selected event summary
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Date", selected_event['event_date'])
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
    details_query = f"""
    SELECT
        fs.ticket_id,
        fs.sale_price,
        fs.base_price,
        fs.discount_amount,
        fs.purchase_channel,
        fs.seat_section,
        fs.seat_row,
        fs.seat_number,
        fs.sale_time,
        d.full_date as sale_date,
        c.first_name || ' ' || c.last_name as customer_name,
        c.customer_type,
        c.loyalty_tier,
        tt.ticket_type_name,
        tt.category as ticket_category,
        p.promo_name,
        p.discount_rate,
        CASE WHEN fa.ticket_id IS NOT NULL THEN 'Yes' ELSE 'No' END as attended,
        fa.scan_timestamp,
        fa.gate_number
    FROM dw.fact_sales fs
    JOIN dw.dim_date d ON fs.sale_date_key = d.date_key
    JOIN dw.dim_customer c ON fs.customer_key = c.customer_key
    JOIN dw.dim_ticket_type tt ON fs.ticket_type_key = tt.ticket_type_key
    LEFT JOIN dw.dim_promotion p ON fs.promotion_key = p.promotion_key
    LEFT JOIN dw.fact_attendance fa ON fs.ticket_id = fa.ticket_id
    WHERE fs.event_key = {selected_event['event_key']}
    ORDER BY fs.sale_price DESC
    """

    details_df = run_query(details_query)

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
    **Ranking Operation:** Identify and rank top/bottom performers

    Apply ranking functions: TOP N, BOTTOM N, TOP %
    """)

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

    # ====================
    # TEAMS RANKING
    # ====================
    if ranking_category == "Teams":
        query = """
        SELECT
            t.team_name,
            t.city,
            t.league,
            t.conference,
            t.division,
            COUNT(DISTINCT e.event_key) as events_hosted,
            COUNT(fs.sales_key) as total_tickets_sold,
            SUM(fs.revenue)::DECIMAL(12,2) as total_revenue,
            AVG(fs.sale_price)::DECIMAL(10,2) as avg_ticket_price,
            COUNT(DISTINCT fs.customer_key) as unique_customers
        FROM dw.fact_sales fs
        JOIN dw.dim_event e ON fs.event_key = e.event_key
        JOIN dw.dim_team t ON e.home_team_key = t.team_key
        GROUP BY t.team_name, t.city, t.league, t.conference, t.division
        ORDER BY total_revenue DESC
        """

        df = run_query(query)

        # Add rankings
        df['revenue_rank'] = df['total_revenue'].rank(ascending=False, method='dense')
        df['tickets_rank'] = df['total_tickets_sold'].rank(ascending=False, method='dense')
        df['price_rank'] = df['avg_ticket_price'].rank(ascending=False, method='dense')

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
                        color='conference',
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
        st.dataframe(
            display_df[['revenue_rank', 'team_name', 'city', 'conference', 'division',
                       'events_hosted', 'total_tickets_sold', 'total_revenue',
                       'avg_ticket_price', 'unique_customers']],
            use_container_width=True
        )

    # ====================
    # VENUES RANKING
    # ====================
    elif ranking_category == "Venues":
        query = """
        SELECT
            v.venue_name,
            v.city,
            v.state,
            v.capacity,
            v.capacity_category,
            COUNT(DISTINCT e.event_key) as events_hosted,
            COUNT(fs.sales_key) as total_tickets_sold,
            SUM(fs.revenue)::DECIMAL(12,2) as total_revenue,
            AVG(fs.sale_price)::DECIMAL(10,2) as avg_ticket_price,
            ROUND(100.0 * COUNT(fs.sales_key) / (v.capacity * COUNT(DISTINCT e.event_key)), 2)
                as avg_capacity_utilization
        FROM dw.fact_sales fs
        JOIN dw.dim_event e ON fs.event_key = e.event_key
        JOIN dw.dim_venue v ON e.venue_key = v.venue_key
        GROUP BY v.venue_name, v.city, v.state, v.capacity, v.capacity_category
        ORDER BY total_revenue DESC
        """

        df = run_query(query)
        df['revenue_rank'] = df['total_revenue'].rank(ascending=False, method='dense')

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
        query = """
        SELECT
            c.customer_id,
            c.first_name || ' ' || c.last_name as customer_name,
            c.customer_type,
            c.loyalty_tier,
            c.city,
            c.state,
            COUNT(fs.sales_key) as total_purchases,
            SUM(fs.revenue)::DECIMAL(12,2) as total_spent,
            AVG(fs.sale_price)::DECIMAL(10,2) as avg_ticket_price,
            COUNT(DISTINCT fs.event_key) as events_attended_count,
            MIN(d.full_date) as first_purchase_date,
            MAX(d.full_date) as last_purchase_date
        FROM dw.fact_sales fs
        JOIN dw.dim_customer c ON fs.customer_key = c.customer_key
        JOIN dw.dim_date d ON fs.sale_date_key = d.date_key
        GROUP BY c.customer_id, c.first_name, c.last_name, c.customer_type,
                 c.loyalty_tier, c.city, c.state
        ORDER BY total_spent DESC
        """

        df = run_query(query)
        df['spending_rank'] = df['total_spent'].rank(ascending=False, method='dense')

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
        query = """
        SELECT
            e.event_date,
            e.event_type,
            t_home.team_name as home_team,
            t_away.team_name as away_team,
            v.venue_name,
            e.rivalry_game_flag,
            COUNT(fs.sales_key) as tickets_sold,
            SUM(fs.revenue)::DECIMAL(12,2) as revenue,
            AVG(fs.sale_price)::DECIMAL(10,2) as avg_price,
            COUNT(DISTINCT fs.customer_key) as unique_customers
        FROM dw.fact_sales fs
        JOIN dw.dim_event e ON fs.event_key = e.event_key
        JOIN dw.dim_team t_home ON e.home_team_key = t_home.team_key
        JOIN dw.dim_team t_away ON e.away_team_key = t_away.team_key
        JOIN dw.dim_venue v ON e.venue_key = v.venue_key
        GROUP BY e.event_date, e.event_type, t_home.team_name, t_away.team_name,
                 v.venue_name, e.rivalry_game_flag
        ORDER BY revenue DESC
        """

        df = run_query(query)
        df['revenue_rank'] = df['revenue'].rank(ascending=False, method='dense')
        df['matchup'] = df['home_team'] + ' vs ' + df['away_team']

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
        query = """
        SELECT
            p.promo_name,
            p.promotion_type,
            p.discount_rate,
            COUNT(fs.sales_key) as tickets_sold,
            SUM(fs.revenue)::DECIMAL(12,2) as revenue_generated,
            SUM(fs.discount_amount)::DECIMAL(12,2) as total_discount,
            AVG(fs.sale_price)::DECIMAL(10,2) as avg_sale_price,
            COUNT(DISTINCT fs.customer_key) as unique_customers,
            COUNT(DISTINCT fs.event_key) as events_used
        FROM dw.fact_sales fs
        JOIN dw.dim_promotion p ON fs.promotion_key = p.promotion_key
        GROUP BY p.promo_name, p.promotion_type, p.discount_rate
        ORDER BY revenue_generated DESC
        """

        df = run_query(query)

        if len(df) == 0:
            st.warning("No promotion data available in the dataset.")
        else:
            df['effectiveness_score'] = (df['revenue_generated'] / df['total_discount']).round(2)
            df['revenue_rank'] = df['revenue_generated'].rank(ascending=False, method='dense')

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
<div style='text-align: center'>
    <p>Sports Ticketing Data Warehouse | IE 6750 | Built with Streamlit</p>
</div>
""", unsafe_allow_html=True)
