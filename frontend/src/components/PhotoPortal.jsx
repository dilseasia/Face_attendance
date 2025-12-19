import { useState, useEffect } from "react";
import { createPortal } from "react-dom";
import { motion, AnimatePresence } from "framer-motion";

export default function PhotoPortal({ children }) {
  const [modalRoot, setModalRoot] = useState(null);

  useEffect(() => {
    setModalRoot(document.getElementById("photo-modal-root"));
  }, []);

  if (!modalRoot) return null;
  return createPortal(children, modalRoot);
}
