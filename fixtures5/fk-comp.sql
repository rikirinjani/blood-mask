USE `synthetic`;
CREATE TABLE `c` (`a` varchar(50) COLLATE utf8mb4_general_ci, `b` varchar(50) COLLATE utf8mb4_general_ci, FOREIGN KEY (`a`,`b`) REFERENCES `p` (`x`,`y`)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE `p` (`x` varchar(50) COLLATE utf8mb4_general_ci, `y` varchar(50) COLLATE utf8mb4_general_ci, PRIMARY KEY (`x`,`y`)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `p` VALUES ('a@example.test','b@example.test');
INSERT INTO `c` VALUES ('A@example.test','b@example.test');
