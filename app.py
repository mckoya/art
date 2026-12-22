"""Browser page for neon_topo. Start with:  streamlit run app.py"""

import io

import streamlit as st

from neon_topo import APPLY_TO, EFFECTS, Settings, load_image, render

st.set_page_config(page_title="possible worlds", layout="wide")
st.title("possible worlds")

upload = st.file_uploader("Your art", type=["png", "jpg", "jpeg", "tif", "tiff"])

with st.sidebar:
    name = st.selectbox("Effect", list(EFFECTS))
    d = Settings()
    s = Settings(
        original=st.slider("Original image opacity", 0.0, 1.0, d.original, 0.05),
        levels=st.slider("Contour levels / density", 4, 40, d.levels),
        glow=st.slider("Glow", 0.0, 3.0, d.glow, 0.1),
        lift=st.slider("Neon lift (0 = your exact colors)", 0.0, 1.0, d.lift, 0.05),
        relief=st.slider("Relief height", 0.0, 0.4, d.relief, 0.01),
        max_side=st.slider("Detail (pixels)", 300, 2000, d.max_side, 100),
        seed=st.number_input("Seed (reshuffle)", 0, 9999, d.seed),
        softness=st.slider("Softness", 0.0, 1.0, d.softness, 0.05),
        haze=st.slider("Dream haze", 0.0, 1.0, d.haze, 0.05),
        drift=st.slider("Smoke drift", 0.0, 1.0, d.drift, 0.05),
        apply_to=st.selectbox("Apply effect to", APPLY_TO),
    )

if upload is None:
    st.info("Upload an image to begin.")
    st.stop()

result = render(load_image(upload, s.max_side), name, s)
st.image(result)

buffer = io.BytesIO()
result.save(buffer, format="PNG")
st.download_button("Download PNG", buffer.getvalue(),
                   file_name=f"{name.lower().replace(' ', '_')}.png",
                   mime="image/png")
