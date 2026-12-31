"use client";

import { useEffect, useRef, useState } from "react";
import mapboxgl from "mapbox-gl";
import "mapbox-gl/dist/mapbox-gl.css";

// Definicja naszych sprytnych kategorii
const CATEGORIES = [
  { id: "mieszkalne", label: "Mieszkaniowe", color: "#D4A373" },
  { id: "gospodarcze", label: "Gosp. i Garaże", color: "#8DA399" },
  { id: "infrastruktura", label: "Infrastruktura (Sieci)", color: "#A0AAB2" },
  { id: "uslugowe", label: "Usługowe / Przemysł", color: "#6B705C" },
  { id: "oze", label: "Odnawialne Źródła", color: "#E9C46A" },
  { id: "inne", label: "Inne", color: "#E3D5CA" },
];

export default function Home() {
  const mapContainerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<mapboxgl.Map | null>(null);

  // --- STANY APLIKACJI ---
  const [activeCategories, setActiveCategories] = useState<string[]>(CATEGORIES.map(c => c.id));
  const [yearRange, setYearRange] = useState<[number, number]>([2016, 2026]);
  const [isLoaded, setIsLoaded] = useState(false);

  // Stany dla Akordeonów
  const [isCatOpen, setIsCatOpen] = useState(true);
  const [isTimeOpen, setIsTimeOpen] = useState(true);

  // --- INICJALIZACJA MAPY ---
  useEffect(() => {
    mapboxgl.accessToken = process.env.NEXT_PUBLIC_MAPBOX_TOKEN || "";
    if (!mapboxgl.accessToken || mapRef.current || !mapContainerRef.current) return;

    mapRef.current = new mapboxgl.Map({
      container: mapContainerRef.current,
      style: "mapbox://styles/mapbox/light-v11",
      center: [19.456, 51.759],
      zoom: 7,
    });

    const map = mapRef.current;

    map.on("load", async () => {
      const response = await fetch("/pozwolenia_probka.geojson");
      const data = await response.json();

      data.features.forEach((feature: any) => {
        const catId = feature.properties.category || "inne";
        feature.properties.color = CATEGORIES.find(c => c.id === catId)?.color || "#E3D5CA";
      });

      map.addSource("pozwolenia", { type: "geojson", data: data });

      // WARSTWA HEATMAPY
      map.addLayer({
        id: "heatmap-layer",
        type: "heatmap",
        source: "pozwolenia",
        maxzoom: 13,
        paint: {
          "heatmap-intensity": ["interpolate", ["linear"], ["zoom"], 7, 0.5, 13, 1.5],
          "heatmap-color": [
            "interpolate", ["linear"], ["heatmap-density"],
            0, "rgba(212, 163, 115, 0)",
            0.2, "#E3D5CA",
            0.5, "#D4A373",
            0.8, "#8DA399",
            1, "#5A6E65"
          ],
          "heatmap-radius": ["interpolate", ["linear"], ["zoom"], 7, 5, 13, 15],
          "heatmap-opacity": ["interpolate", ["linear"], ["zoom"], 7, 0.8, 12, 0]
        }
      });

      // WARSTWA PUNKTÓW
      const oldestDate = new Date("2016-01-01").getTime();
      const newestDate = new Date("2026-12-31").getTime();

      map.addLayer({
        id: "points-layer",
        type: "circle",
        source: "pozwolenia",
        minzoom: 10,
        paint: {
          "circle-color": ["get", "color"],
          "circle-radius": ["interpolate", ["linear"], ["zoom"], 10, 1.5, 15, 5],
          "circle-opacity": [
            "interpolate", ["linear"], ["get", "timestamp"],
            oldestDate, 0.2,
            newestDate, 1.0
          ],
          "circle-stroke-width": ["interpolate", ["linear"], ["zoom"], 10, 0, 14, 0, 15, 1],
          "circle-stroke-color": "#ffffff",
          "circle-stroke-opacity": [
            "interpolate", ["linear"], ["get", "timestamp"], oldestDate, 0.2, newestDate, 1.0
          ]
        }
      });

      // Zmiana kursora
      map.on("mouseenter", "points-layer", () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", "points-layer", () => {
        map.getCanvas().style.cursor = "";
      });

      // Akcja na kliknięcie w punkt
      map.on("click", "points-layer", (e) => {
        if (!e.features || e.features.length === 0) return;
        const feature = e.features[0];

        const coordinates = (feature.geometry as any).coordinates.slice() as [number, number];
        const props = feature.properties || {};

        const nr_wniosku = props.nr_wniosku || props.numer_gunb || "Brak numeru";
        const data = props.data_wplywu || "Brak daty";
        const miejscowosc = props.miejscowosc || "";
        const ulica = props.ulica || "";
        const nr_domu = props.nr_domu || "";
        const szczegoly = props.szczegoly_inwestycji || "Brak opisu";

        const adres = [miejscowosc, ulica, nr_domu].filter(Boolean).join(", ") || "Brak dokładnego adresu";

        const popupContent = `
          <div class="p-1 min-w-[240px] max-w-[300px] font-sans text-gray-800">
            <div class="text-[10px] font-bold text-gray-400 mb-1 uppercase tracking-wider">${nr_wniosku}</div>
            <h3 class="text-sm font-semibold mb-2 text-gray-900">${adres}</h3>
            <div class="text-xs bg-gray-50 p-2 rounded border border-gray-100 mb-2 leading-relaxed">
              ${szczegoly}
            </div>
            <div class="text-xs text-gray-500 flex justify-between">
              <span class="font-semibold">Data wpływu:</span> 
              <span>${data}</span>
            </div>
          </div>
        `;

        new mapboxgl.Popup({ closeButton: true, closeOnClick: true, maxWidth: "320px" })
          .setLngLat(coordinates)
          .setHTML(popupContent)
          .addTo(map);
      });

      setIsLoaded(true);
    });

    return () => map.remove();
  }, []);

  // --- NOWY SYSTEM FILTROWANIA (Reaguje na wszystkie zmiany) ---
  useEffect(() => {
    if (!mapRef.current || !isLoaded) return;

    // Przeliczamy lata na milisekundy (aby zrównać z timestampem z Pythona)
    const minTimestamp = new Date(`${yearRange[0]}-01-01T00:00:00Z`).getTime();
    const maxTimestamp = new Date(`${yearRange[1]}-12-31T23:59:59Z`).getTime();

    // Konstruujemy połączone filtry logiczne dla Mapboxa (ALL = muszą być spełnione oba warunki)
    const filterExpression = [
      "all",
      ["in", ["get", "category"], ["literal", activeCategories]],
      [">=", ["get", "timestamp"], minTimestamp],
      ["<=", ["get", "timestamp"], maxTimestamp]
    ]as any;

    mapRef.current.setFilter("heatmap-layer", filterExpression);
    mapRef.current.setFilter("points-layer", filterExpression);
  }, [activeCategories, yearRange, isLoaded]);

  // Prosta funkcja aktualizująca tylko stan kategorii
  const toggleCategory = (categoryId: string) => {
    setActiveCategories(prev => prev.includes(categoryId)
      ? prev.filter(id => id !== categoryId)
      : [...prev, categoryId]
    );
  };

  return (
    <main className="h-screen w-screen bg-[#F9F8F6] relative font-sans">
      <div className="absolute top-6 left-6 z-10 bg-white/80 backdrop-blur-md p-6 rounded-2xl shadow-sm border border-gray-100">
        <h1 className="text-2xl font-light text-gray-800 tracking-tight">Mapa Inwestycji</h1>
        <p className="text-sm text-gray-500 mt-1">Gęstość i czas powstawania</p>
      </div>

      {/* Pływające menu filtrów z prawej strony (Akordeon) */}
      <div className="absolute top-6 right-6 z-10 w-72 space-y-4">

        {/* SEKCJA 1: Kategorie */}
        <div className="bg-white/90 backdrop-blur-md rounded-2xl shadow-sm border border-gray-100 overflow-hidden">
          <button
            onClick={() => setIsCatOpen(!isCatOpen)}
            className="w-full flex items-center justify-between p-5 bg-white/50 hover:bg-white/80 transition-colors"
          >
            <h2 className="text-sm font-semibold text-gray-800 uppercase tracking-wider">Kategorie</h2>
            <span className="text-gray-400 text-xs">{isCatOpen ? '▲' : '▼'}</span>
          </button>

          {isCatOpen && (
            <div className="px-5 pb-5 space-y-3 pt-2">
              {CATEGORIES.map(category => {
                const isActive = activeCategories.includes(category.id);
                return (
                  <div key={category.id} className="flex items-center justify-between group cursor-pointer" onClick={() => toggleCategory(category.id)}>
                    <div className="flex items-center gap-3">
                      <div className="w-3 h-3 rounded-full transition-opacity" style={{ backgroundColor: category.color, opacity: isActive ? 1 : 0.3 }} />
                      <span className={`text-sm transition-colors ${isActive ? "text-gray-700" : "text-gray-400"}`}>
                        {category.label}
                      </span>
                    </div>
                    <button className={`text-lg transition-opacity ${isActive ? "opacity-100 text-gray-600" : "opacity-30 text-gray-400"}`}>
                      {isActive ? "👁️" : "🙈"}
                    </button>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* SEKCJA 2: Oś czasu */}
        <div className="bg-white/90 backdrop-blur-md rounded-2xl shadow-sm border border-gray-100 overflow-hidden">
          <button
            onClick={() => setIsTimeOpen(!isTimeOpen)}
            className="w-full flex items-center justify-between p-5 bg-white/50 hover:bg-white/80 transition-colors"
          >
            <h2 className="text-sm font-semibold text-gray-800 uppercase tracking-wider">Zakres Czasu</h2>
            <span className="text-gray-400 text-xs">{isTimeOpen ? '▲' : '▼'}</span>
          </button>

          {isTimeOpen && (
            <div className="px-5 pb-5 pt-2 space-y-4">
              {/* Suwak Min */}
              <div>
                <div className="flex justify-between text-xs text-gray-500 mb-2">
                  <span>Od roku:</span>
                  <span className="font-semibold text-gray-700">{yearRange[0]}</span>
                </div>
                <input
                  type="range"
                  min="2016"
                  max={yearRange[1]}
                  value={yearRange[0]}
                  onChange={(e) => setYearRange([parseInt(e.target.value), yearRange[1]])}
                  className="w-full h-1 bg-gray-200 rounded-lg appearance-none cursor-pointer accent-[#D4A373]"
                />
              </div>

              {/* Suwak Max */}
              <div>
                <div className="flex justify-between text-xs text-gray-500 mb-2">
                  <span>Do roku:</span>
                  <span className="font-semibold text-gray-700">{yearRange[1]}</span>
                </div>
                <input
                  type="range"
                  min={yearRange[0]}
                  max="2026"
                  value={yearRange[1]}
                  onChange={(e) => setYearRange([yearRange[0], parseInt(e.target.value)])}
                  className="w-full h-1 bg-gray-200 rounded-lg appearance-none cursor-pointer accent-[#D4A373]"
                />
              </div>
            </div>
          )}
        </div>

      </div>

      <div ref={mapContainerRef} className="h-full w-full" />
    </main>
  );
}