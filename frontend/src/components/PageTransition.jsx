import { motion } from 'motion/react';
import { pageVariants } from '../animations/pageVariants';

export default function PageTransition({ children }) {
  return (
    <motion.div
      variants={pageVariants}
      initial="initial"
      animate="animate"
      style={{
        width: '100%',
        minHeight: '100%',
      }}
    >
      {children}
    </motion.div>
  );
}
