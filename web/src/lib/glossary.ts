// Definiciones cortas, reutilizadas por el glosario y por los "¿qué es esto?".
export interface Term { id: string; term: string; short: string; long?: string }

export const GLOSSARY: Term[] = [
  { id: 'log-loss', term: 'Log-loss',
    short: 'Castiga cuánta probabilidad le di a lo que no pasó. Más bajo es mejor; un modelo que diga 1/3 a todo saca 1,0986.',
    long: 'Es −log de la probabilidad que le asigné al resultado que ocurrió, promediado sobre los partidos. Premia estar seguro y acertar, y castiga fuerte estar seguro y fallar. Las diferencias que importan son de milésimas.' },
  { id: 'rps', term: 'RPS',
    short: 'Ranked Probability Score: como el log-loss, pero sabe que el empate queda entre local y visita. Más bajo es mejor.',
    long: 'Compara las probabilidades acumuladas (local; local o empate) con lo que pasó. Equivocarse por "un escalón" (decir local cuando fue empate) cuesta menos que por dos.' },
  { id: 'cierre', term: 'Cierre',
    short: 'Las probabilidades del mercado justo antes del partido, sin el margen de la casa. Es la vara más difícil que existe.',
    long: 'Uso Pinnacle, Betfair Exchange o el promedio de casas, en ese orden, y les quito el margen con el método de Shin. Al cierre el mercado ya incorporó alineaciones, lesiones y todo el dinero informado.' },
  { id: 'clv', term: 'CLV',
    short: 'Closing Line Value: cuánto mejor fue la cuota que tomé que la cuota justa del cierre. Positivo y sostenido es la señal de ventaja real.',
    long: 'Tiene mucha menos varianza que la ganancia: con pocas apuestas la ganancia es casi pura suerte, el CLV no tanto.' },
  { id: 'ic', term: 'IC 95 %',
    short: 'Intervalo de confianza: el rango de valores compatibles con los datos. Si cruza el cero, la diferencia no está demostrada.',
    long: 'Lo calculo por bootstrap (remuestreo de partidos o de fechas). Lo escribo entre corchetes: [−0,0079; −0,0024].' },
  { id: 'walk-forward', term: 'Walk-forward',
    short: 'Cada predicción usó solo partidos anteriores a esa fecha: el modelo nunca ve el futuro.',
    long: 'Avanzo fecha a fecha reentrenando con lo que ya se había jugado, como si estuviera prediciendo en vivo. Un test automático revisa que ninguna variable use información posterior.' },
  { id: 'validacion', term: 'Validación',
    short: 'Las temporadas 2019/20 a 2023/24: aquí comparé variantes y elegí el modelo.' },
  { id: 'prueba-final', term: 'Prueba final',
    short: 'Las temporadas 2024/25 y 2025/26, guardadas sin mirar y abiertas una sola vez con el modelo ya elegido.' },
  { id: 'baseline', term: 'Baseline',
    short: 'Un modelo simple y conocido (Dixon-Coles, CatBoost con pi-ratings) que el mío tiene que superar para valer algo.' },
  { id: 'fuerza-neta', term: 'Fuerza neta',
    short: 'Cuánto mejor que el promedio de su liga es un equipo, en goles esperados log. 0 = equipo medio; +0,3 ≈ marca 35 % más de lo que recibe.' },
  { id: 'niveles', term: 'Bronce, Plata, Oro',
    short: 'Mis criterios de éxito, escritos antes de empezar: Bronce = ganarle a mis baselines; Plata = acercarme al cierre; Oro = ventaja para apostar (CLV positivo).' },
];

export function term(id: string): Term {
  const t = GLOSSARY.find((g) => g.id === id);
  if (!t) throw new Error(`Término desconocido: ${id}`);
  return t;
}
