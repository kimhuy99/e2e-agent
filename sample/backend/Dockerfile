# Node 26 chạy trực tiếp file .ts (type stripping) nên backend không cần bước build.
FROM node:26-alpine
WORKDIR /app
ENV NODE_ENV=production
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src ./src
USER node
EXPOSE 3000
CMD ["node", "src/index.ts"]
