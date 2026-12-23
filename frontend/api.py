"""Thin cached client for the EPIDASH FastAPI backend."""
import os

import requests
import streamlit as st

API_URL = os.getenv("EPIDASH_API_URL", "http://127.0.0.1:8000").rstrip("/")
API_KEY = os.getenv("EPIDASH_API_KEY")


class ApiError(Exception):
    pass


def _headers():
    return {"X-API-Key": API_KEY} if API_KEY else {}


def _raise(r):
    if r.status_code >= 400:
        try:
            detail = r.json().get("detail", r.text)
        except Exception:
            detail = r.text
        raise ApiError(f"{r.status_code}: {detail}")


@st.cache_data(ttl=60, show_spinner=False)
def get(path: str, **params) -> object:
    try:
        r = requests.get(API_URL + path, params={k: v for k, v in params.items() if v is not None},
                         headers=_headers(), timeout=120)
    except requests.RequestException as e:
        raise ApiError(f"Backend not reachable at {API_URL} ({type(e).__name__}). Start it with: uvicorn app.main:app") from e
    _raise(r)
    ct = r.headers.get("content-type", "")
    return r.json() if "json" in ct else r.text


def post(path: str, json=None, files=None, params=None) -> object:
    try:
        r = requests.post(API_URL + path, json=json, files=files, params=params, headers=_headers(), timeout=180)
    except requests.RequestException as e:
        raise ApiError(f"Backend not reachable at {API_URL} ({type(e).__name__})") from e
    _raise(r)
    return r.json()


def clear():
    st.cache_data.clear()
