import React, { useState, useEffect } from 'react';
import { FiBell, FiUser, FiLogOut } from 'react-icons/fi';
import { motion, AnimatePresence } from 'framer-motion';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';

export default function Header() {
  const [logs, setLogs] = useState([]);
  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const username = localStorage.getItem("username") || "User";
  const navigate = useNavigate();
  const [latestSeen, setLatestSeen] = useState(null);
  const [hasNewLogs, setHasNewLogs] = useState(false);

  const toggleNotifications = () => {
    setNotifOpen(!notifOpen);
    setProfileOpen(false);

    if (!notifOpen) {
      setHasNewLogs(false);
      if (logs.length > 0) {
        const latestTime = logs[0].date + " " + logs[0].time;
        setLatestSeen(latestTime);
      }
    }
  };

  const toggleProfile = () => {
    setProfileOpen(!profileOpen);
    setNotifOpen(false);
  };

  useEffect(() => {
    fetchLogs();
    const interval = setInterval(fetchLogs, 15000);
    return () => clearInterval(interval);
  }, []);

  const fetchLogs = async () => {
    try {
      const res = await axios.get("http://localhost:8000/api/logs");
      const newLogs = res.data.logs.slice(0, 5);
      setLogs(newLogs);

      if (newLogs.length > 0) {
        const latestTime = newLogs[0].date + " " + newLogs[0].time;
        if (latestTime !== latestSeen && !notifOpen) {
          setHasNewLogs(true);
        }
      }
    } catch (err) {
      console.error("Failed to fetch logs", err);
    }
  };

  const handleLogout = () => {
    localStorage.clear();
    navigate("/");
  };

  return (
    <motion.div
      className="flex justify-between items-center px-8 py-4 border-b bg-white/80 backdrop-blur-md shadow-lg rounded-b-2xl relative"
      initial={{ opacity: 0, y: -18 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5 }}
      style={{
        background: 'linear-gradient(90deg, #f0f4ff 60%, #e0e7ff 100%)',
      }}
    >
      <div className="flex items-center gap-3">
        <h1 className="text-2xl font-bold tracking-tight text-blue-700 flex items-center gap-2">
          Dashboard
          <span className="ml-2 text-xs font-semibold text-green-700 bg-green-100 px-2 py-0.5 rounded-full shadow animate-pulse border border-green-200">
            ● Live
          </span>
        </h1>
        <span className="ml-4 text-green-600 text-sm hidden md:inline">● All Systems Operational</span>
      </div>
 
      <div className="flex items-center space-x-6 relative">
        {/* 🔔 Bell */}
        <div className="relative">
          <motion.button
            whileTap={{ scale: 0.9, rotate: -10 }}
            whileHover={{ scale: 1.15 }}
            className="relative p-2 rounded-full bg-blue-50 hover:bg-blue-100 transition shadow"
            onClick={toggleNotifications}
            aria-label="Notifications"
          >
            <FiBell className="text-xl text-blue-700" />
            {hasNewLogs && (
              <span className="absolute -top-1 -right-1 w-2.5 h-2.5 bg-red-500 rounded-full border-2 border-white"></span>
            )}
          </motion.button>
          <AnimatePresence>
            {notifOpen && (
              <motion.div
                className="absolute right-0 mt-3 w-80 bg-white/95 backdrop-blur-lg border rounded-2xl shadow-2xl z-50 overflow-hidden"
                initial={{ opacity: 0, y: -10, scale: 0.95 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: -10, scale: 0.95 }}
                transition={{ duration: 0.25 }}
              >
                <div className="px-5 py-3 border-b font-semibold text-blue-700 bg-blue-50">
                  🔔 Recent Attendance
                </div>
                <ul className="max-h-64 overflow-auto">
                  {logs.length === 0 ? (
                    <li className="px-5 py-4 text-sm text-gray-500 text-center">No recent entries</li>
                  ) : (
                    logs.map((log, i) => (
                      <li key={i} className="px-5 py-3 text-sm border-b hover:bg-blue-50 transition">
                        <div className="font-medium text-gray-800">{log.name} <span className="text-xs text-gray-400">(ID: {log.employee_id})</span></div>
                        <div className="text-xs text-gray-500">
                          {log.date} @ {log.time} — <span className="capitalize">{log.camera}</span>
                        </div>
                      </li>
                    ))
                  )}
                </ul>
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* 👤 Profile */}
        <div className="relative">
          <motion.button
            whileTap={{ scale: 0.9, rotate: 8 }}
            whileHover={{ scale: 1.15 }}
            className="p-2 rounded-full bg-blue-50 hover:bg-blue-100 transition shadow"
            onClick={toggleProfile}
            aria-label="Profile"
          >
            <FiUser className="text-xl text-blue-700" />
          </motion.button>
          <AnimatePresence>
            {profileOpen && (
              <motion.div
                className="absolute right-0 mt-3 w-56 bg-white/95 backdrop-blur-lg border rounded-2xl shadow-2xl z-50 overflow-hidden"
                initial={{ opacity: 0, y: -10, scale: 0.95 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: -10, scale: 0.95 }}
                transition={{ duration: 0.25 }}
              >
                <div className="px-5 py-4 border-b flex items-center gap-3">
                  <div className="w-10 h-10 rounded-full bg-blue-100 flex items-center justify-center text-blue-700 text-2xl font-bold shadow">
                    {username[0]?.toUpperCase() || "U"}
                  </div>
                  <div>
                    <div className="text-xs text-gray-500">Signed in as</div>
                    <div className="font-semibold text-gray-800">{username}</div>
                  </div>
                </div>
                <button
                  onClick={handleLogout}
                  className="w-full px-5 py-3 text-left hover:bg-blue-50 text-red-600 font-medium flex items-center gap-2 transition"
                >
                  <FiLogOut /> Logout
                </button>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </motion.div>
  );
}
