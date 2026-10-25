program main
    implicit none
    integer :: values(3) = [1, 2, 3]
    if (sum(values) /= 6) error stop 1
    print '(a)', 'fixture ok'
end program main
