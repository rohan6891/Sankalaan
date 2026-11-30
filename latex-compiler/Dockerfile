# Base pinned by digest for reproducible builds (refresh deliberately, then rebuild).
FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34

# TeX Live + publisher classes (IEEEtran, acmart, llncs, elsarticle live in
# texlive-publishers) + fonts used by those classes + pandoc for DOCX export.
# texlive-plain-generic provides binhex.tex, required by acmart under pdflatex.
RUN apt-get update && apt-get install -y --no-install-recommends \
        texlive-latex-base \
        texlive-latex-recommended \
        texlive-latex-extra \
        texlive-plain-generic \
        texlive-luatex \
        texlive-publishers \
        texlive-science \
        texlive-fonts-recommended \
        texlive-fonts-extra \
        lmodern \
        pandoc \
    && rm -rf /var/lib/apt/lists/*

# Drop-in classes that are not part of TeX Live (e.g. Springer Nature's
# sn-jnl.cls) — see texmf/README.md. Installed into the local TEXMF tree.
COPY texmf/ /usr/local/share/texmf/tex/latex/local/
RUN mktexlsr

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py .

EXPOSE 8080
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
