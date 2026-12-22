# The image version has to match @playwright/test in e2e/package.json.
FROM mcr.microsoft.com/playwright:v1.66.0-noble
WORKDIR /tests
RUN npm install --global pnpm@12.29.0
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY frontend/package.json frontend/
COPY e2e/package.json e2e/
RUN pnpm install --frozen-lockfile --filter e2e
COPY e2e e2e
WORKDIR /tests/e2e
CMD ["pnpm", "exec", "playwright", "test"]
