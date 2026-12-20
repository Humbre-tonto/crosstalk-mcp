FROM python:3.12-slim
# Lets the official MCP Registry verify that this image belongs to the server in server.json.
LABEL io.modelcontextprotocol.server.name="io.github.Humbre-tonto/crosstalk-mcp"
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY crosstalk_mcp.py .
# Persist the SQLite db on a volume; set RELAY_TOKEN to require auth.
ENV PORT=8765 \
    RELAY_DB=/data/relay.db
VOLUME ["/data"]
EXPOSE 8765
ENTRYPOINT ["python", "crosstalk_mcp.py"]
