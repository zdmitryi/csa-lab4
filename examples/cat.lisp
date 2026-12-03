(setq c (getc))
(loop ()
  (if (= c -1)
      0
      (do
        (out 1 c)
        (setq c (getc))
        (recur))))
