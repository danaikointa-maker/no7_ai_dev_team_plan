FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
COPY apps/dashboard/package.json ./apps/dashboard/package.json
RUN npm ci --workspace @no7/dashboard
COPY apps/dashboard ./apps/dashboard
RUN chown -R node:node /app
USER node
WORKDIR /app/apps/dashboard
EXPOSE 5173
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
