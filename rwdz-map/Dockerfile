# 1. Lekki obraz Node.js
FROM node:20-alpine

# 2. Ustawiamy katalog roboczy w kontenerze
WORKDIR /app

# 3. Kopiujemy informacje o paczkach i instalujemy zależności
COPY package.json package-lock.json* ./
RUN npm ci

# 4. Kopiujemy całą resztę kodu aplikacji
COPY . .

# 5. Odbieramy argument z docker-compose i ustawiamy jako zmienną na czas buildu
ARG NEXT_PUBLIC_MAPBOX_TOKEN
ENV NEXT_PUBLIC_MAPBOX_TOKEN=$NEXT_PUBLIC_MAPBOX_TOKEN

# 6. Budujemy aplikację produkcyjną
RUN npm run build

# 7. Wystawiamy port
EXPOSE 3000

# 8. Komenda startowa
CMD ["npm", "start"]