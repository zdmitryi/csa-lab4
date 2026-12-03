(setq eof 0)

(defun on-input ()
  (do
    (setq c (in 0))
    (if (= c -1)
        (setq eof 1)
        (out 1 c))))

(interrupt-handler on-input 0)

(loop () (if (= eof 0) (recur) 0))
(print-char 10)
