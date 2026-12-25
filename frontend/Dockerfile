# Build the React app, then serve it with nginx, which also forwards API calls to the backend.
FROM node:22-alpine AS build
WORKDIR /web
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# Empty = same origin: the browser calls /auth, /chat... on the page's own address and nginx
# forwards them. No CORS, and the refresh cookie stays first-party.
ENV VITE_API_URL=""
RUN npm run build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /web/dist /usr/share/nginx/html
EXPOSE 80
