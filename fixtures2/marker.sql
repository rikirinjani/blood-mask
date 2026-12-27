USE `synthetic`;
CREATE TABLE `m` (`a` varchar(50) COLLATE utf8mb4_general_ci, `b` varchar(50) COLLATE utf8mb4_general_ci, `c` int) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `m` (`b`,`a`,`c`) VALUES ('bee1','aye1',10),('bee2',NULL,20),('', 'aye3',NULL);
