(setq n (read-int-line))
(setq data (buf 64))

(for i 0 n (mem-set (+ data (* i 4)) (read-int-line)))

(for i 0 n
  (for j 0 (- n 1)
    (if (> (mem-get (+ data (* j 4))) (mem-get (+ data (* (+ j 1) 4))))
        (do
          (setq t (mem-get (+ data (* j 4))))
          (mem-set (+ data (* j 4)) (mem-get (+ data (* (+ j 1) 4))))
          (mem-set (+ data (* (+ j 1) 4)) t)))))

(for i 0 n
  (do
    (print-int (mem-get (+ data (* i 4))))
    (if (< i (- n 1)) (print-char 32))))
(print-char 10)
