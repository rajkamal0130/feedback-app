/**
 * framer-motion feature bundle, loaded lazily by <LazyMotion> in main.tsx so the
 * animation engine is split out of the entry chunk. `domAnimation` covers animate,
 * variants, exit (AnimatePresence) and hover/tap/focus gestures — everything the app uses.
 */
import { domAnimation } from 'framer-motion'

export default domAnimation
