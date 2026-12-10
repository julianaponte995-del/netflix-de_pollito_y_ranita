/**
 * Single source of truth for "Una cosita llamada amor".
 * To add a new year/episode in the future, append an object to EPISODES
 * (or move an item out of UPCOMING_EPISODES) and paste the video/thumbnail URLs.
 */

export const SERIES_CONFIG = {
  title: 'Una cosita llamada amor',
  badge: 'SERIE ORIGINAL',
  yearsSpan: '2022 – 2026',
  matchText: '100% para ustedes',
  maturityRating: '∞+',
  seasonsLabel: '1 temporada',
  genres: ['Romance', 'Documental', 'Comedia', 'Aventura'],
  cast: ['Pollito', 'Ranita'],
  synopsis:
    'Desde abril de 2022, cada año juntos ha sido un capítulo inolvidable. Esta serie reúne nuestros mejores momentos, viajes, risas y canciones en una historia que apenas comienza.',
  heroImageUrl: './assets/covers/hero.jpg',
  pin: {
    enabled: false,
    code: '0422',
    hint: 'Mes y año en que comenzó todo',
  },
  profiles: [
    {
      id: 'pollito',
      name: 'Pollito',
      tagline: 'Co-protagonista',
    },
    {
      id: 'ranita',
      name: 'Ranita',
      tagline: 'Co-protagonista',
    },
  ],
};

export const EPISODES = [
  {
    id: 'ep-2022',
    number: 1,
    year: 2022,
    title: 'Capítulo 1 · El comienzo (2022)',
    synopsis:
      'Abril marcó el inicio de esta historia. Primeras citas, primeras fotos y la certeza de que algo muy especial acababa de empezar.',
    duration: '2 min 11 s',
    songTitle: 'Algo que se quede',
    songArtist: 'Grupo Niche',
    accentGradient: 'linear-gradient(135deg, #4b151b 0%, #1c1224 100%)',
    thumbnailUrl: './assets/covers/thumb-2022.jpg',
    videoUrl: './media/videos/cap-2022.mp4',
  },
  {
    id: 'ep-2023',
    number: 2,
    year: 2023,
    title: 'Capítulo 2 · Creciendo juntos (2023)',
    synopsis:
      'Un año lleno de aprendizaje, aventuras cotidianas, celebraciones compartidas y recuerdos que se quedaron para siempre.',
    duration: '2 min 22 s',
    songTitle: 'Millones',
    songArtist: 'Camilo',
    accentGradient: 'linear-gradient(135deg, #1b2f45 0%, #161822 100%)',
    thumbnailUrl: './assets/covers/thumb-2023.jpg',
    videoUrl: './media/videos/cap-2023.mp4',
  },
  {
    id: 'ep-2024',
    number: 3,
    year: 2024,
    title: 'Capítulo 3 · Complicidad (2024)',
    synopsis:
      'Más viajes, bromas internas, metas cumplidas y esa tranquilidad única de saber que estamos en el equipo correcto.',
    duration: '2 min 24 s',
    songTitle: 'Enamorarte mil veces',
    songArtist: 'Fonseca & Manuel Medrano',
    accentGradient: 'linear-gradient(135deg, #1a3d31 0%, #141c1d 100%)',
    thumbnailUrl: './assets/covers/thumb-2024.jpg',
    videoUrl: './media/videos/cap-2024.mp4',
  },
  {
    id: 'ep-2025',
    number: 4,
    year: 2025,
    title: 'Capítulo 4 · Más fuertes que nunca (2025)',
    synopsis:
      'Cada foto de este año guarda un instante de cariño, proyectos compartidos y momentos que vale la pena volver a vivir.',
    duration: '2 min 24 s',
    songTitle: 'En vivo y en directo',
    songArtist: 'Fonseca',
    accentGradient: 'linear-gradient(135deg, #4a2d16 0%, #1a1516 100%)',
    thumbnailUrl: './assets/covers/thumb-2025.jpg',
    videoUrl: './media/videos/cap-2025.mp4',
  },
  {
    id: 'ep-2026',
    number: 5,
    year: 2026,
    title: 'Capítulo 5 · El presente (2026)',
    synopsis:
      'Lo que somos hoy, hasta esta Navidad: todo lo vivido, todo lo construido y la emoción de todo lo que aún nos espera.',
    duration: '2 min 24 s',
    songTitle: 'Into the Sun',
    songArtist: 'BTS',
    accentGradient: 'linear-gradient(135deg, #4f111c 0%, #171a2b 100%)',
    thumbnailUrl: './assets/covers/thumb-2026.jpg',
    videoUrl: './media/videos/cap-2026.mp4',
  },
];

export const UPCOMING_EPISODES = [
  {
    id: 'ep-2027',
    number: 6,
    year: 2027,
    title: 'Capítulo 6 · Próximamente (2027)',
    releaseLabel: 'Estreno en 2027',
    synopsis:
      'La historia continúa. Muy pronto agregaremos los nuevos viajes, aventuras y canciones del próximo año juntos.',
  },
];
