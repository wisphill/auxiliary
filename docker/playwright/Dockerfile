FROM mcp/playwright:latest

# Ensure the global tool knows where the pre-installed browsers are
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
# RUN npm install -g playwright@1.58.2 @playwright/mcp

WORKDIR /app

EXPOSE 8000

CMD ["--host","0.0.0.0","--port","8000","--browser","chromium"]
