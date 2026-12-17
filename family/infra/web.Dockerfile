FROM node:26-slim AS build
RUN npm install -g pnpm@12
WORKDIR /app
COPY web/package.json web/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY web .
ARG API_URL=http://api:4128
ENV API_URL=$API_URL
RUN pnpm build

FROM node:26-slim
WORKDIR /app
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
COPY --from=build /app/public ./public
USER node
ENV HOSTNAME=0.0.0.0 PORT=4127
EXPOSE 4127
CMD ["node", "server.js"]
