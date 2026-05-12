import folium
from folium.plugins import Draw
import streamlit as st
from streamlit_folium import st_folium
from streamlit_image_select import image_select
import json

import geopandas as gpd
from shapely.geometry import Polygon
import matplotlib.pyplot as plt
from ridge_map import RidgeMap, FontManager
from plotting import create_map

#========= Page config
st.set_page_config(
    page_title="ridgemapp",
    page_icon="🖼️",
    initial_sidebar_state="collapsed"
    #layout="wide",
     )

#load example styles
with open('map_styles.json', 'r') as json_file:
    map_styles = json.load(json_file)

#========== APP

st.title('ridgemapp')
st.markdown("### Create elevation maps in no time")
st.markdown("**Select area > Chose style > Customise > Download > Print and share**")
st.markdown("""---""") 

#========== Sidebar


# ========= Make selection
# Draw rectangle on map and get coordinates to use
st.markdown('Draw an rectangle on the map to select area')
m = folium.Map()
Draw(draw_options={
                "polyline": False,
                "rectangle": True,
                "circle": False,
                "circlemarker": False,
                "marker":False,
                "polygon":False
            }).add_to(m)

map_selection = st_folium(m, width=800, height=450)
if map_selection["last_active_drawing"]!= None:
    bl = map_selection["last_active_drawing"]["geometry"]['coordinates'][0][0]
    tr = map_selection["last_active_drawing"]["geometry"]['coordinates'][0][2]

#=========== Select style from image
st.markdown('Select a style')
captions=["Dark", "Transparent", "Comic", "Flat"]

# Track style changes
if "current_style_id" not in st.session_state:
    st.session_state.current_style_id = 0

style_id = image_select(
    label="",
    images=[ "examples/dark.png",
        "examples/transparent.png",
        "examples/comic.png",
        "examples/flat.png"],
    captions=captions,
    index = st.session_state.current_style_id,
    return_value ="index",
    key="style_selected"
)

# Detect style change
style_changed = False
if style_id != st.session_state.current_style_id:
    style_changed = True
    st.session_state.current_style_id = style_id
    st.session_state.update_map = False
    # Update session state with new style values
    style_selected = map_styles[captions[style_id]]
    st.session_state.custom_title = style_selected["title"]
    st.session_state.custom_fig_shape = style_selected["fig_shape"]
    st.session_state.custom_bg_transparent = style_selected["bg_transparent"]
    st.session_state.custom_bg_color = style_selected["bg_color"]
    st.session_state.custom_title_pos = style_selected["title_pos"]
    st.session_state.custom_title_font = style_selected["title_font"]
    st.session_state.custom_title_fontsize = style_selected["title_fontsize"]
    st.session_state.custom_title_color = style_selected["title_color"]
    st.session_state.custom_title_bg_color = style_selected["title_bg_color"]
    st.session_state.custom_title_bg_alpha = style_selected["title_bg_alpha"]
    st.session_state.custom_num_lines = style_selected["num_lines"]
    st.session_state.custom_linewidth = style_selected["linewidth"]
    st.session_state.custom_line_color = style_selected["line_color"]
    st.session_state.custom_elevation_pts = style_selected["elevation_pts"]
    st.session_state.custom_vertical_ratio = style_selected["vertical_ratio"]
    st.session_state.custom_water_ntile = style_selected["water_ntile"]
    st.session_state.custom_lake_flatness = style_selected["lake_flatness"]
else:
    style_selected = map_styles[captions[style_id]]

# ========== Customise map
style_updated = {}
font_styles = ['Calibri','Cambria','Candara', 'Courier New', 'DejaVu Sans','Ebrima', 'Gabriola','Impact',
             'Lucida Console','Segoe Print', 'Segoe UI', 'Tahoma','Times New Roman', 'Ubuntu', "Verdana"]
title_positions = ['top left', 'top right', 'bottom left', 'bottom right']
fig_shapes = ["square", "rectangle"]

# Initialize session state for form defaults if not set
if "custom_title" not in st.session_state:
    st.session_state.custom_title = style_selected["title"]
if "custom_fig_shape" not in st.session_state:
    st.session_state.custom_fig_shape = style_selected["fig_shape"]
if "custom_bg_transparent" not in st.session_state:
    st.session_state.custom_bg_transparent = style_selected["bg_transparent"]
if "custom_bg_color" not in st.session_state:
    st.session_state.custom_bg_color = style_selected["bg_color"]
if "custom_title_pos" not in st.session_state:
    st.session_state.custom_title_pos = style_selected["title_pos"]
if "custom_title_font" not in st.session_state:
    st.session_state.custom_title_font = style_selected["title_font"]
if "custom_title_fontsize" not in st.session_state:
    st.session_state.custom_title_fontsize = style_selected["title_fontsize"]
if "custom_title_color" not in st.session_state:
    st.session_state.custom_title_color = style_selected["title_color"]
if "custom_title_bg_color" not in st.session_state:
    st.session_state.custom_title_bg_color = style_selected["title_bg_color"]
if "custom_title_bg_alpha" not in st.session_state:
    st.session_state.custom_title_bg_alpha = style_selected["title_bg_alpha"]
if "custom_num_lines" not in st.session_state:
    st.session_state.custom_num_lines = style_selected["num_lines"]
if "custom_linewidth" not in st.session_state:
    st.session_state.custom_linewidth = style_selected["linewidth"]
if "custom_line_color" not in st.session_state:
    st.session_state.custom_line_color = style_selected["line_color"]
if "custom_elevation_pts" not in st.session_state:
    st.session_state.custom_elevation_pts = style_selected["elevation_pts"]
if "custom_vertical_ratio" not in st.session_state:
    st.session_state.custom_vertical_ratio = style_selected["vertical_ratio"]
if "custom_water_ntile" not in st.session_state:
    st.session_state.custom_water_ntile = style_selected["water_ntile"]
if "custom_lake_flatness" not in st.session_state:
    st.session_state.custom_lake_flatness = style_selected["lake_flatness"]

with st.form(key="Create map"):
    style_custom = {}
    st.markdown("Customise map style")
    col1, col2 = st.columns([2,1], gap="medium")
    with col1:
        style_custom["title"] = st.text_input("Title (optional)", st.session_state.custom_title, key="custom_title")
    with col2:
        style_custom["fig_shape"] = st.selectbox('Shape',options=fig_shapes,index=fig_shapes.index(st.session_state.custom_fig_shape), key="custom_fig_shape")
    with st.expander("More style options"):
        st.markdown("**Background**")
        col3a, col3b, col3c = st.columns([1,1,2], gap="small")
        with col3a:
            style_custom["bg_transparent"] = st.checkbox('Transparent',value=st.session_state.custom_bg_transparent, key="custom_bg_transparent")
        with col3b:
            style_custom["bg_color"] = st.color_picker("Colour", st.session_state.custom_bg_color, key="custom_bg_color")

        st.markdown("")
        st.markdown("**Title**")
        col3,col4,col5,col6 = st.columns([1.2,1.7,1,1], gap="small")
        with col3:
            style_custom["title_pos"] = st.selectbox('Position',options=title_positions,index=title_positions.index(st.session_state.custom_title_pos), key="custom_title_pos")
        with col4:
            style_custom["title_font"] = st.selectbox('Font',options=font_styles, index= font_styles.index(st.session_state.custom_title_font), key="custom_title_font")
        with col5:
            style_custom["title_fontsize"] = st.slider("Fontsize", min_value=10, max_value=60, value=st.session_state.custom_title_fontsize, key="custom_title_fontsize")
        with col6:
            style_custom["title_color"] = st.color_picker('Colour', st.session_state.custom_title_color, key="custom_title_color")
        col6a,col6b,col6c = st.columns([1,1.2,2], gap="small")
        with col6a:
            style_custom["title_bg_color"] = st.color_picker('Background colour', st.session_state.custom_title_bg_color, key="custom_title_bg_color")
        with col6b:
            style_custom["title_bg_alpha"] = st.slider("Background opacity", min_value=0.0, max_value=1.0, value=st.session_state.custom_title_bg_alpha,
            help="0=transparent, 1=solid", key="custom_title_bg_alpha")
        
        st.markdown("")
        st.markdown("**Ridge lines**")
        col7,col8,col9 = st.columns([1,1,2], gap="small")
        with col7:
            style_custom["num_lines"] = st.slider("Number of lines", min_value=30, max_value=150, value=st.session_state.custom_num_lines, key="custom_num_lines")
        with col8:
            style_custom["linewidth"] = st.slider("Linewidth", min_value=1, max_value=6, value=st.session_state.custom_linewidth, key="custom_linewidth")
        with col9:
            style_custom["line_color"] = st.color_picker('Colour', st.session_state.custom_line_color, key="custom_line_color")
        col10,col11,col12,col13 = st.columns([1,1,1,1], gap="small")
        with col10:
            style_custom["elevation_pts"] = st.slider("Elevation points", min_value=10, max_value=200, value=st.session_state.custom_elevation_pts, help="The more points, the smoother the ridge lines", key="custom_elevation_pts")
        with col11:
            style_custom["vertical_ratio"] = st.slider("Vertical ratio", min_value=10, max_value=150, value=st.session_state.custom_vertical_ratio, help="How steep or flat hills are displayed", key="custom_vertical_ratio")
        with col12:
            style_custom["water_ntile"] = st.slider("Water ntile", min_value=0, max_value=8, value=st.session_state.custom_water_ntile, help="Set to 0 if you do not want any water marked", key="custom_water_ntile")
        with col13:
            style_custom["lake_flatness"] = st.slider("Lake flatness", min_value=0, max_value=8, value=st.session_state.custom_lake_flatness, help="Set to 0 if you do not want any water marked", key="custom_lake_flatness")

    button_update_map = st.form_submit_button('Update')
st.markdown('Your ridgemap design! :point_down: :tada:')

# ========== Manage session states
#st.markdown("Button: " + str(button_update_map))
#map updates
if "update_map" not in st.session_state:
    st.session_state.update_map = False
if (st.session_state.style_selected) & (button_update_map==False):
   st.session_state.update_map = False
if button_update_map:
    st.session_state.update_map = True

#st.markdown("Session state: " + str(st.session_state.update_map))

# Create map when area selected and update with custom map styles
if map_selection["last_active_drawing"] != None:
    # If style just changed, use the new style_selected
    if style_changed:
        style = style_selected
    elif st.session_state.update_map:
        style = style_custom
    else:
        style = style_selected
    fig = create_map(style, bl, tr)
    st.pyplot(fig)
elif st.session_state.update_map:
    st.markdown('**Select area first**')
    fig = "None" 
else:
    fig = "None" 

#export image
if fig != "None":
    plt.savefig("ridgemaps.png", bbox_inches="tight", dpi=300, pad_inches=0, transparent=style["bg_transparent"])
    with open("ridgemaps.png", "rb") as image:
        png = st.download_button(
            label="Download png",
            data=image,
            file_name="ridgemap.png",
            mime="image/png"
        )
    plt.savefig("ridgemaps.svg", bbox_inches="tight", pad_inches=0)
    with open("ridgemaps.svg", "rb") as svg:
        svg = st.download_button(
            label="Download svg",
            data=svg,
            file_name="ridgemaps.svg"
        )
