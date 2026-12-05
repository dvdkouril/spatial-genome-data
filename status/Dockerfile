FROM node:24-alpine

WORKDIR /app
RUN npm install -g pnpm@11
COPY package.json pnpm-lock.yaml ./
RUN pnpm install --prod --frozen-lockfile
COPY server.js ./

ENV PORT=8080 NODE_ENV=production

# The cluster requires non-root containers; the node image ships UID 1000 ("node").
USER 1000
EXPOSE 8080
CMD ["node", "server.js"]
