FROM node:22-bookworm-slim AS build

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
# 증적 화면이 샘플 데이터 대신 실제 API를 호출하게 한다 (FE/README.md '데이터 모드').
ENV NEXT_PUBLIC_EVIDENCE_API=live
RUN npm run build

FROM node:22-bookworm-slim AS runtime

ENV NODE_ENV=production
ENV PORT=3000

WORKDIR /app

# Vinext's standalone output contains the compiled application and only the
# packages required to run it. Do not copy the build-stage node_modules,
# which includes the entire development toolchain.
COPY --from=build /app/dist/standalone ./

EXPOSE 3000

CMD ["node", "server.js"]
