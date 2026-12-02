FROM debian:trixie-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      python3 kicad kicad-symbols kicad-footprints kicad-templates \
 && rm -rf /var/lib/apt/lists/* \
 && kicad-cli version \
 && /usr/bin/python3 -c "import pcbnew; print(pcbnew.GetBuildVersion())" \
 && test -r /usr/share/kicad/template/sym-lib-table \
 && test -r /usr/share/kicad/template/fp-lib-table \
 && install -d -o 10001 -g 10001 /app /app/runs /home/proad

WORKDIR /app
COPY proad.py cad.py ./
COPY web/ web/

ENV HOME=/home/proad PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
USER 10001:10001
EXPOSE 8080
CMD ["/usr/bin/python3", "proad.py", "serve"]
