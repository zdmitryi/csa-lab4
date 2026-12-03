(defun is-prime (n)
  (if (< n 2)
      0
      (loop ((i 2) (result 1))
        (if (and (<= (* i i) n) (= result 1))
            (do
              (if (= (% n i) 0)
                  (setq result 0))
              (recur (+ i 1) result))
            result))))

(print-int (is-prime (read-int-line)))
(print-char 10)
