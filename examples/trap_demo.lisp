(setq eof 0)
(setq nested 0)

(defun on-input ()
  (do
    (setq c (in 0))
    (if (= c -1)
        (setq eof 1)
        (do
          (out 1 c)
          (if (= c 65)
              (do
                (ei)
                (loop () (if (= nested 0) (recur) 0))
                (out 1 62))
              (setq nested 1))))))

(interrupt-handler on-input 0)

(loop () (if (= eof 0) (recur) 0))
(print-char 10)
