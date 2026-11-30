# Drop-in LaTeX classes

Everything in this folder is installed into the compiler image's local TEXMF tree.
Use it for document classes that are **not part of TeX Live**.

## Springer Nature journals (`sn-jnl`)

Springer distributes `sn-jnl.cls` with its official LaTeX template (not on CTAN):

1. Download the "Springer Nature LaTeX template" (v3.1 or later) from Springer's
   author-support page or Overleaf.
2. Copy `sn-jnl.cls` and the `sn-*.bst` files into this folder.
3. Rebuild the image: `docker compose build latex-compiler`.

`GET http://localhost:8080/capabilities` shows which classes the image can compile.
