import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from trend_analysis import (
    prepare_trend_data, get_growing_declining, generate_insights,
    plot_trend_linechart, plot_small_multiples, get_available_years,
    filter_boroughs, calculate_trend_changes, sort_by_change
)

st.set_page_config(
    page_title="London Cycling Rates",
    page_icon="bicyclist",
)

st.markdown('<style>div.appview-container{background-color: #f7f6f4;}</style>',unsafe_allow_html=True)
st.markdown('<style>div[data-testid="stForm"]{background-color: #fcfbfb;}</style>',unsafe_allow_html=True)
st.markdown('<style>section[data-testid="stSidebar"]{background-color: #dfdedd;}</style>',unsafe_allow_html=True)

st.title('Cycling rates in London')


# ========== DATA & SETUP
# Load data
@st.cache_data
def load_data():
    import os
    script_dir = os.path.dirname(os.path.abspath(__file__))
    csv_path = os.path.join(script_dir, "cycling_rates_london_cleaned_2016-2021.csv")
    df = pd.read_csv(csv_path)
    
    year_cols = ['2016', '2017', '2018', '2019', '2020', '2021']
    for col in year_cols:
        df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
    
    return df
    
df = load_data()

available_years = get_available_years(df)
first_year = available_years[0]
last_year = available_years[-1]
has_2022 = 2022 in available_years

display_dict = {'E09000007': 'CMD', 'E09000001': 'CTY', 'E09000012': 'HCK', 'E09000013': 'HMS', 'E09000014': 'HGY',
             'E09000019': 'ISL', 'E09000020': 'KNS', 'E09000022': 'LAM', 'E09000023': 'LSH', 'E09000025': 'NWM',
             'E09000028': 'SWR', 'E09000030': 'TOW', 'E09000032': 'WNS', 'E09000033': 'WST', 'E09000002': 'BAR',
             'E09000003': 'BRN', 'E09000004': 'BXL',  'E09000005': 'BRT',  'E09000006': 'BRM',  'E09000008': 'CRD',
             'E09000009': 'ELG',  'E09000010': 'ENF',  'E09000011': 'GRN',  'E09000015': 'HRW',  'E09000016': 'HVG',
             'E09000017': 'HDN',  'E09000018': 'HNS',  'E09000021': 'KNG',  'E09000024': 'MRT',  'E09000026': 'RDB',
             'E09000027': 'RCH',  'E09000029': 'STN',  'E09000031': 'WTH'}


# ========== SIDEBAR
# Customise map
st.sidebar.subheader("Customise visual")

with st.form(key ='Form1'):
    with st.sidebar:
        main_title = st.text_input("Title", "Cycling rates in London")
        title_fontsize = st.number_input("Title fontsize", min_value=10, max_value=35, value=30)
        clr_title = st.color_picker('Title colour', '#184e77')
        clr_background = st.color_picker('Background colour', '#f7f6f4')
        clr_value = st.color_picker('Highlight value colour', '#1e6091')
        clr_line = st.color_picker('Line colour', '#168aad')
        clr_area = st.color_picker('Area colour', '#76c893')
        alpha_area = st.number_input("Area opacity (0=transparent, 1=solid)",min_value=0.00, max_value=1.00, value=0.5)
        submitted = st.form_submit_button('Update map')

# =========== FILTER SELECTIONS

row_0, row_01 = st.columns([1,2])

with st.form(key='columns_in_form'):
    st.markdown('**Change selection**')
    col1, col2 = st.columns(2)
    with col1:
        purpose = st.radio("Cycling purpose",('Any', 'Leisure', 'Travel'))
    with col2:
        frequency = st.radio("Cycling frequency", ('At least once per month', 'At least once per week', 'At least 3 times per week', 'At least 5 times per week'))
    submitted = st.form_submit_button('Update map')

footer = "Source: Active Lives Survey | Design: Lisa Hornung"
subtitle = "Proportion of people cycling " + frequency.lower() + " for " + purpose.lower() + " purpose (%)"

if not has_2022:
    st.info(f"📅 **Data Note**: Current dataset contains data from {first_year} to {last_year}. 2022 data is not available. Trend analysis is based on the available years.")

st.write("")

# =========== TREND ANALYSIS USING REUSABLE MODULE
trend_data, trend_years = prepare_trend_data(df, purpose, frequency)
growing, declining = get_growing_declining(trend_data, top_n=3)
sorted_boroughs = list(trend_data['Area name'])
insights = generate_insights(trend_data, trend_years)

year_cols = [str(y) for y in trend_years]

# =========== VISUALISATION

# Map view

## Plotting
#filter data set based on input
data = df[(df["ONS Code"].isin(display_dict.keys())) & (df["Frequency"] == frequency) & 
        (df["Purpose"]==purpose)].reset_index(drop=True)
data["Display name"] = data["ONS Code"].map(display_dict)

if data.empty:
    st.warning("No data available for the selected filters.")
    st.stop()

# ========= Layout
# Initialise Figure and define layout
#8,7 | 10, 8.75
layout = [
        ["___","___","___","___","ENF","___","___","___"],
        ["___","___","HRW","BRN","HGY","WTH","___","___"],
        ["HDN","ELG","BRT","CMD","ISL","HCK","RDB","HVG"],
        ["HNS","HMS","KNS","WST","CTY","TOW","NWM","BAR"],
        ["___","RCH","WNS","LAM","SWR","LSH","GRN","BXL"],
        ["___","___","KNG","MRT","CRD","BRM","___","___"],
        ["___","___","___","STN","___","___","___","___"],
        ]
fig,axs = plt.subplot_mosaic(layout, figsize=(12,9), empty_sentinel="___") 
fig.set_facecolor(clr_background)
plt.subplots_adjust(wspace=0.1, hspace=0.1, left=0.05, right=0.95, bottom=0.05, top=0.9)

#=========== Plotting
# plotting boroughs
y_values = year_cols       
x_values = list(range(1, len(year_cols)+1))
height = max(data[y_values].max()) + 30

##loop through data
for ax_code in axs:
    data_filtered = data[data["Display name"] == ax_code]
    
    if len(data_filtered) == 0:
        axs[ax_code].text(1.05, height-10, ax_code, fontsize=10, ha="left", va='top', color="#888888")
        axs[ax_code].set_xlim(xmin=0.8, xmax=6.2)
        axs[ax_code].set_ylim(ymax=height, ymin=0) 
        axs[ax_code].set_facecolor(clr_background)    
        axs[ax_code].axis("off")
        continue
    
    row = data_filtered.iloc[0]
    values = list(row[y_values].values)
        
    #display name of borough
    axs[ax_code].text(1.05, height-10, ax_code, fontsize=10, ha="left", va='top', color="#111111")
    
    #plot area chart
    axs[ax_code].fill_between(x_values, values, zorder=1, color=clr_area, alpha=0.7,
                    linewidth=0)   
    axs[ax_code].plot(x_values, values, zorder=2, 
             color=clr_line,linewidth=2.5)    
    
    #plot last value dot
    axs[ax_code].scatter(max(x_values), values[-1], zorder=3,color=clr_line)
    
    #display most recent % value
    axs[ax_code].text(max(x_values)-0.05, height-7, '{:,.0f}%'.format(values[-1]), 
             ha="right", fontsize=20, fontweight='bold', va='top', color=clr_value)
        
    #format axis
    axs[ax_code].set_xlim(xmin=0.8, xmax=6.2)
    axs[ax_code].set_ylim(ymax=height, ymin=0) 
    axs[ax_code].set_facecolor(clr_background)    
    axs[ax_code].axis("off")

#============= Legend           
lgd = fig.add_axes([0.82, 0.05, 0.1, 0.1])
sample_row = data.iloc[0]
sample_values = list(sample_row[y_values].values)
lgd.text(1.05,height-3,sample_row["Display name"], fontsize=8, ha="left", va='top', color="#111111")
lgd.fill_between(x_values, sample_values, zorder=1,color="#999999", alpha=0.7,linewidth=0)    
lgd.plot(x_values, sample_values, zorder=2,color="#333333",linewidth=1.5)    
lgd.scatter(max(x_values), sample_values[-1], zorder=3,color="#333333")
lgd.text(max(x_values)-0.05, height-2, '{:,.0f}%'.format(sample_values[-1]), 
        ha="right", fontsize=15, fontweight='bold', va='top', color="#333333")
lgd.set_xlim(xmin=0.8, xmax=6.2)
lgd.set_ylim(ymax=height, ymin=0) 
lgd.set_facecolor("#E4E4E4")
for pos in ["top", "bottom", "right", "left"]:
    lgd.spines[pos].set_visible(False)
lgd.set_xticks([1,len(x_values)], [year_cols[0], year_cols[-1]],fontsize = 10)
lgd.set_yticks([])
lgd.annotate('latest\nrate', xy=(max(x_values)+0.3, height-10), xycoords='data', xytext=(10, 0), textcoords='offset points', 
                   fontsize=11, ha='left', va='center', annotation_clip=False,
                    arrowprops=dict(arrowstyle="->",facecolor='black'))
lgd.annotate('borough', xy=(min(x_values)+0.2, height-1), xycoords='data', xytext=(0, 16), textcoords='offset points', 
                   fontsize=11, ha='center', va='center', annotation_clip=False,
                    arrowprops=dict(arrowstyle="->",facecolor='black'))


#=============== Text           
## Add titles and footer
y_pos = 1.05
x_pos = 0.05

fig.text(x_pos, y_pos, main_title, fontsize=title_fontsize, ha='left',va="top",
             fontweight="bold",  color=clr_title)
fig.text(x_pos, y_pos-(title_fontsize*0.2*0.01), subtitle, fontsize=15, ha='left',va="top",
             fontweight="normal",   color="#111111")
fig.text(x_pos, -0.05, footer, fontsize=11, ha='left',va="center",
             fontweight="normal",  linespacing=1.5, color="#111111")


#============ London wide stats
inner = df[(df["Area name"]=="Inner London") & (df["Frequency"]==frequency) & (df["Purpose"]==purpose)][year_cols[-1]].iloc[0]
outer = df[(df["Area name"]=="Outer London") & (df["Frequency"]==frequency) & (df["Purpose"]==purpose)][year_cols[-1]].iloc[0]
london = df[(df["Area name"]=="London") & (df["Frequency"]==frequency) & (df["Purpose"]==purpose)][year_cols[-1]].iloc[0]

fig.text(x_pos, y_pos-0.14,  f"Total {year_cols[-1]}: " + '{:,.0f}%'.format(london), fontsize=15, ha='left',va="top",
         fontweight="bold",color=clr_value)
fig.text(x_pos, y_pos-0.18, "Inner: " + '{:,.0f}%'.format(inner) + "  |  Outer: " + '{:,.0f}%'.format(outer) , 
         fontsize=11, ha='left',va="top", fontweight="regular",color="#111111")

st.pyplot(fig)

# ============ TREND VISUALISATION
st.write("")
st.write("")
st.subheader(f"Trend Analysis {trend_years[0]}-{trend_years[-1]}")

if not has_2022:
    st.caption(f"*Note: Trend analysis covers {trend_years[0]}-{trend_years[-1]}. 2022 data is not available in the current dataset.*")

if not growing.empty or not declining.empty:
    col_grow, col_decline = st.columns(2)
    
    with col_grow:
        st.markdown("**Growth Leaders**")
        if not growing.empty:
            for _, row in growing.iterrows():
                st.write(f"• {row['Area name']}: +{row['trend_change_pp']:.2f}pp ({row['trend_change_pct']:.1f}%)")
    
    with col_decline:
        st.markdown("**Largest Declines**")
        if not declining.empty:
            for _, row in declining.iloc[::-1].iterrows():
                st.write(f"• {row['Area name']}: {row['trend_change_pp']:.2f}pp ({row['trend_change_pct']:.1f}%)")
    
    st.write("")
    
    if not growing.empty and not declining.empty:
        fig_trend = plot_trend_linechart(trend_data, trend_years, growing, declining)
        if fig_trend is not None:
            st.pyplot(fig_trend)
    
    st.write("")
    st.write("")
    st.markdown("**Small Multiples: All Boroughs Sorted by Change**")
    st.caption("*Sorted by trend_change_pp descending (same order used for both line chart and small multiples)*")
    
    fig_multi = plot_small_multiples(trend_data, trend_years)
    if fig_multi is not None:
        st.pyplot(fig_multi)
    
    st.write("")
    st.write("")
    st.markdown("**Data Insights Summary**")
    
    for insight in insights:
        st.markdown(f"- {insight}")

## ======= Download
st.write("")
st.write("")

# download data
csv = data[['ONS Code', 'Area name'] + year_cols].to_csv(index=False)

st.download_button(
    label="Download data as CSV",
    data=csv,
    file_name='london_cycling_rates_%s_%s.csv' % (purpose.lower(), frequency.lower()),
    mime='text/csv',
)

#download image
plt.savefig("london_cycling_rates.png",bbox_inches="tight", pad_inches=0.2)
with open("london_cycling_rates.png", "rb") as file:
    btn = st.download_button(
            label="Download image",
            data=file,
            file_name="london_cycling_rates.png",
            mime="image/png"
          )

st.write("")
st.subheader("About")
st.markdown("Data source: [Active Lives Survey 2021](https://www.gov.uk/government/statistics/walking-and-cycling-statistics-england-2021)")
st.markdown("App created by Lisa Hornung. Visit my [website](https://inside-numbers.com/) or follow me on [Github](https://github.com/Lisa-Ho), [Mastodon](https://fosstodon.org/@LisaHornung), [Twitter](https://twitter.com/LisaHornung_).")
